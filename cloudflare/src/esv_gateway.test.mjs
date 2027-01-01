import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import test from "node:test";
import { Miniflare } from "miniflare";
import { esvContainerSettings, handleEsvRequest } from "./esv_gateway.ts";
import { grantEsvPreview } from "./esv_quota.ts";

const settings = { ESV_PREVIEWS_ENABLED: "true", ESV_API_TOKEN: "private-test-token" };
const url = "https://api.esv.org/v3/passage/text/";
const query = {
  q: "1 Corinthians 3:2-5",
  "include-headings": "false",
  "include-verse-numbers": "true",
  "include-first-verse-numbers": "true",
  "include-footnotes": "false",
  "include-short-copyright": "true",
  "include-passage-references": "false",
  "line-length": "0",
};
const request = (params = {}, endpoint = url, init = {}) =>
  new Request(endpoint + "?" + new URLSearchParams({ ...query, ...params }), {
    headers: { authorization: "Token worker-managed", cookie: "private" },
    ...init,
  });
const environment = (status = 204) => ({
  ...settings,
  AUTH_RATE_LIMITER: {
    getByName(name) {
      assert.equal(name, "esv-preview-global");
      return {
        async fetch(req) {
          assert.equal(req.url, "http://rate-limit.internal/esv-preview");
          assert.equal(req.method, "POST");
          return new Response(null, { status });
        },
      };
    },
  },
});

test("the web role alone can request previews and never receives the secret", () => {
  const source = readFileSync(new URL("./index.ts", import.meta.url), "utf8");
  const [, web, others] = source.split(/export class (?:Web|Document)Container/);
  assert.match(web, /"api.esv.org",/);
  assert.match(web, /handleEsvRequest\(request, environment\)/);
  assert.match(web, /\.\.\.esvContainerSettings\(env\)/);
  assert.doesNotMatch(web, /env\.ESV_API_TOKEN/);
  assert.doesNotMatch(others, /api\.esv\.org|handleEsvRequest|esvContainerSettings|ESV_API_TOKEN/);
  for (const token of [undefined, " ", "secret"]) {
    for (const flag of [undefined, "TRUE", "false", "true"]) {
      for (const disable of [undefined, "false", "true"]) {
        const enabled = flag === "true" && !!token?.trim();
        assert.deepEqual(esvContainerSettings({
          ESV_API_TOKEN: token, ESV_PREVIEWS_ENABLED: flag, WEB_DISABLED: disable,
        }), {
          ESV_PREVIEWS_ENABLED: String(enabled),
          ESV_API_TOKEN: enabled ? "worker-managed" : "",
          WEB_DISABLED: String(enabled && disable === "true"),
        });
      }
    }
  }
});

test("only the allowed GET is reconstructed with Worker authorization", async () => {
  for (const q of ["1 Corinthians 3:2-5", "John 3:16", "Psalm 23:1-6", "Psalm 119:1-176", "Psalm 23", "Psalm 150", "Test 1:1-500"]) {
    const result = await handleEsvRequest(request({ q }), environment(), async (upstream) => {
      assert.equal(upstream.method, "GET");
      assert.equal(upstream.redirect, "manual");
      assert.equal(upstream.cache, "no-store");
      assert.equal(upstream.url, request({ q }).url);
      assert.equal(upstream.headers.get("authorization"), "Token private-test-token");
      assert.equal(upstream.headers.has("cookie"), false);
      return Response.json({ passages: [] }, { headers: { "set-cookie": "private" } });
    });
    assert.equal(result.status, 200);
    assert.equal(result.headers.get("cache-control"), "private, no-store");
    assert.equal(result.headers.has("set-cookie"), false);
    assert.deepEqual(await result.json(), { passages: [] });
  }
});

test("disabled, malformed or expanded requests do not reach the provider", async () => {
  let hits = 0;
  const upstream = async () => { hits++; return Response.json({}); };
  for (const req of [
    ...["", "John", "John 3", "John 3:0", "John 3:7-6", "Test 1:1-501", "Psalm 0", "Psalm 151", "Psalm 23-24",
      "John 3:1-4:2", "John 3:1,2", "John 3:1\n", "John 3:16a"].map(q => request({ q })),
    ...Object.keys(query).map(key => request({ [key]: "invalid" })),
    request({ extra: "1" }),
    request({}, url, { method: "POST" }),
    request({}, url, { headers: {} }),
    request({}, url, { headers: { authorization: "Token private-test-token" } }),
    request({}, "https://api.esv.org:444/v3/passage/text/"),
    request({}, "http://api.esv.org/v3/passage/text/"),
    request({}, "https://example.org/v3/passage/text/"),
    request({}, "https://api.esv.org/v3/passage/html/"),
    new Request(request().url + "&q=John+3:16", request()),
  ]) {
    assert.equal((await handleEsvRequest(req, environment(), upstream)).status, 403);
  }
  for (const change of [{ ESV_API_TOKEN: "" }, { ESV_PREVIEWS_ENABLED: "false" }]) {
    assert.equal((await handleEsvRequest(request(), { ...environment(), ...change }, upstream)).status, 403);
  }
  assert.equal(hits, 0);
});

test("errors and redirects fail closed without forwarding credentials or diagnostics", async () => {
  let hits = 0;
  for (const status of [200, 429, 500]) {
    const result = await handleEsvRequest(request(), environment(status), async () => { hits++; });
    assert.equal(result.status, status === 429 ? 429 : 503);
  }
  assert.equal(hits, 0);
  for (const fetcher of [
    async () => Response.redirect("https://example.org/"),
    async () => { throw Error("private"); },
    async () => new Response("private", { status: 500 }),
  ]) {
    const result = await handleEsvRequest(request(), environment(), fetcher);
    assert.equal(result.status, 502);
    assert.equal(result.headers.has("location"), false);
    assert.equal(await result.text(), "");
  }
});

test("all rolling windows limit bursts across boundaries and after wraparound", async () => {
  const state = new Map();
  const transaction = {
    async get(keys) {
      return Array.isArray(keys) ? new Map(keys.map(k => [k, state.get(k)])) : state.get(keys);
    },
    async put(values) {
      for (const [k, value] of Object.entries(values)) state.set(k, value);
    },
  };
  for (let hour = 0; hour < 5; hour++) {
    const start = hour * 3_600_000 + 59_999;
    for (let n = 0; n < 1000; n++) {
      const now = start + Math.floor(n / 60) * 60_000;
      assert.equal(await grantEsvPreview(transaction, now), true);
      if (n === 59) assert.equal(await grantEsvPreview(transaction, now + 1), false);
    }
    assert.equal(await grantEsvPreview(transaction, start + 3_599_999), false);
  }
  assert.equal(await grantEsvPreview(transaction, 86_400_000 + 59_998), false);
  assert.equal(await grantEsvPreview(transaction, 86_400_000 + 59_999), true);
  assert.equal(state.size, 5001);
});

test("workerd enforces the same global limit on concurrent requests", async (t) => {
  const read = name => stripTypeScriptTypes(readFileSync(new URL(name, import.meta.url), "utf8"));
  const limiter = read("./auth_rate_limiter.ts");
  const runtime = new Miniflare({
    compatibilityDate: "2026-07-17",
    modules: true,
    bindings: settings,
    durableObjects: { AUTH_RATE_LIMITER: { className: "AuthRateLimiter", useSQLite: true } },
    script: `
      import { DurableObject } from "cloudflare:workers";
      ${read("./esv_gateway.ts")}
      ${read("./esv_quota.ts")}
      ${limiter.slice(limiter.indexOf("const ROUTE_LIMITS"))}
      export default {
        async fetch(req, env) {
          return handleEsvRequest(req, env, async () => Response.json({}));
        }
      };
    `,
  });
  t.after(() => runtime.dispose());
  const results = await Promise.all(Array.from({ length: 61 }, () =>
    runtime.dispatchFetch(request().url, { headers: { authorization: "Token worker-managed" } })));
  assert.equal(results.filter(r => r.status === 200).length, 60);
  assert.equal(results.filter(r => r.status === 429).length, 1);
});
