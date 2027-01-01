import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { request } from "node:http";
import { stripTypeScriptTypes } from "node:module";
import test from "node:test";
import { Miniflare } from "miniflare";

// A synthetic Request in Node does not reproduce workerd's empty body stream.
// Send real HTTP through the gateway and a Durable Object RPC boundary.
test("web gateway forwards bodyless reads and preserves POST bodies across RPC", async (t) => {
  const gateway = readFileSync(new URL("./web_container_gateway.ts", import.meta.url), "utf8");
  const runtime = new Miniflare({
    compatibilityDate: "2026-07-17",
    modules: true,
    durableObjects: { WEB: { className: "Web" } },
    script: `
      import { DurableObject } from "cloudflare:workers";
      ${stripTypeScriptTypes(gateway)}
      export class Web extends DurableObject {
        async fetchWithReadiness(req) {
          return new Response(null, { headers: {
            "x-method": req.method,
            "x-length": req.headers.get("content-length") ?? "absent",
            "x-body": req.body === null ? "absent" : await req.text(),
            "x-id": req.headers.get("x-id"),
            "x-query": new URL(req.url).search,
          } });
        }
      }
      export default {
        async fetch(req, env) {
          const headers = new Headers(req.headers);
          headers.set("x-id", "worker-id");
          const result = await fetchWebContainer(env.WEB.getByName("web"), req, { headers });
          return result.response;
        }
      };
    `,
  });
  t.after(() => runtime.dispose());
  const url = new URL("/?page=1", await runtime.ready);
  const send = (method, length, body) => new Promise((resolve, reject) => {
    const headers = length === undefined ? {} : { "content-length": length };
    request(url, { method, headers, agent: false }, (res) => {
      res.resume();
      resolve(res);
    }).on("error", reject).end(body);
  });

  for (const method of ["GET", "HEAD"]) {
    for (const length of [undefined, "0"]) {
      const res = await send(method, length);
      assert.equal(res.statusCode, 200);
      assert.equal(res.headers["x-method"], method);
      assert.equal(res.headers["x-length"], "absent");
      assert.equal(res.headers["x-body"], "absent");
      assert.equal(res.headers["x-id"], "worker-id");
      assert.equal(res.headers["x-query"], "?page=1");
    }
    const invalid = await send(method, "4", "data");
    assert.equal(invalid.statusCode, 400);
    assert.equal(invalid.headers["retry-after"], undefined);
  }

  const post = await send("POST", "4", "data");
  assert.equal(post.statusCode, 200);
  assert.equal(post.headers["x-method"], "POST");
  assert.equal(post.headers["x-body"], "data");
  assert.equal(post.headers["x-length"], "4");
});
