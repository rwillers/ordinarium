import assert from "node:assert/strict";
import test from "node:test";

import { fetchWebContainer } from "./web_container_gateway.ts";


class FakeContainer {
  constructor(responses) {
    this.responses = [...responses];
    this.requests = [];
  }

  async fetchWithReadiness(request, forceReadinessCheck) {
    this.requests.push(request);
    this.forceReadinessChecks ||= [];
    this.forceReadinessChecks.push(forceReadinessCheck);
    const response = this.responses.shift();
    if (response instanceof Error) {
      throw response;
    }
    return response;
  }
}

const immediateRetries = {
  sleep: async () => undefined,
  random: () => 0.5,
};

const transientResponse = (message = "Failed to start container: port timeout") =>
  new Response(message, {
    status: 500,
    headers: { "content-type": "text/plain;charset=UTF-8" },
  });


test("safe requests retry recognized container startup failures", async () => {
  const container = new FakeContainer([
    transientResponse(),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/login"),
    immediateRetries,
  );

  assert.equal(result.response.status, 200);
  assert.equal(await result.response.text(), "ready");
  assert.equal(result.retryOutcome, "succeeded");
  assert.equal(result.attempts, 2);
  assert.equal(container.requests.length, 2);
  assert.deepEqual(container.forceReadinessChecks, [false, true]);
});


test("repeated transient startup failures become a controlled 503", async () => {
  const container = new FakeContainer([
    transientResponse(),
    transientResponse("Container suddenly disconnected, try again"),
    new Response("There is no Container instance available at this time.", {
      status: 503,
    }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/"),
    immediateRetries,
  );

  assert.equal(result.response.status, 503);
  assert.equal(result.response.headers.get("retry-after"), "1");
  assert.deepEqual(await result.response.json(), {
    error: "web_container_unavailable",
  });
  assert.equal(result.retryOutcome, "exhausted");
  assert.equal(result.attempts, 3);
  assert.equal(container.requests.length, 3);
  assert.deepEqual(container.forceReadinessChecks, [false, true, true]);
});


test("safe requests recover from a thrown container RPC failure", async () => {
  const container = new FakeContainer([
    new Error("internal container RPC error"),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/"),
    immediateRetries,
  );

  assert.equal(result.response.status, 200);
  assert.equal(result.retryOutcome, "succeeded");
  assert.equal(result.attempts, 2);
  assert.deepEqual(container.forceReadinessChecks, [false, true]);
});


test("recognized platform HTTP responses are retried", async () => {
  const container = new FakeContainer([
    new Response(
      "Allocation failed: You Are Requesting Too Many Containers Per Second; retry later",
      { status: 429 },
    ),
    new Response("There is no Container instance available at this time.", {
      status: 503,
    }),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/"),
    immediateRetries,
  );

  assert.equal(result.response.status, 200);
  assert.equal(result.retryOutcome, "succeeded");
  assert.equal(result.attempts, 3);
  assert.deepEqual(container.forceReadinessChecks, [false, false, true]);
});


test("application JSON 503 responses are not retried", async () => {
  const applicationFailure = Response.json(
    { error: "database_unavailable" },
    { status: 503 },
  );
  const container = new FakeContainer([
    applicationFailure,
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/"),
    immediateRetries,
  );

  assert.equal(result.response.status, 503);
  assert.deepEqual(await result.response.json(), {
    error: "database_unavailable",
  });
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
  assert.deepEqual(container.forceReadinessChecks, [false]);
});


test("application text 503 responses are not retried", async () => {
  const message = "The database is temporarily unavailable. Please try again.";
  const container = new FakeContainer([
    new Response(message, {
      status: 503,
      headers: {
        "content-type": "text/plain;charset=UTF-8",
        "retry-after": "1",
      },
    }),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/service/1"),
    immediateRetries,
  );

  assert.equal(result.response.status, 503);
  assert.equal(await result.response.text(), message);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
  assert.deepEqual(container.forceReadinessChecks, [false]);
});


test("bare transient-looking statuses are not retried", async () => {
  for (const status of [429, 502, 503, 504]) {
    const container = new FakeContainer([
      new Response("application response", { status }),
      new Response("ready", { status: 200 }),
    ]);

    const result = await fetchWebContainer(
      container,
      new Request("https://ordinarium.com/"),
      immediateRetries,
    );

    assert.equal(result.response.status, status);
    assert.equal(result.retryOutcome, "none");
    assert.equal(result.attempts, 1);
    assert.equal(container.requests.length, 1);
  }
});


test("application 500 responses are not retried", async () => {
  const applicationFailure = new Response("<h1>Internal Server Error</h1>", {
    status: 500,
    headers: { "content-type": "text/html;charset=utf-8" },
  });
  const container = new FakeContainer([applicationFailure]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/service/1"),
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
});


test("unrecognized text application failures are not retried", async () => {
  const applicationFailure = new Response("Application request failed", {
    status: 500,
    headers: { "content-type": "text/plain;charset=UTF-8" },
  });
  const container = new FakeContainer([applicationFailure]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/service/1"),
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
});


test("oversized text failures return without waiting for clone cancellation", async () => {
  const body = "Failed to start container:" + "x".repeat(1024);
  const applicationFailure = new Response(body, {
    status: 500,
    headers: { "content-type": "text/plain;charset=UTF-8" },
  });
  const container = new FakeContainer([applicationFailure]);

  const result = await Promise.race([
    fetchWebContainer(
      container,
      new Request("https://ordinarium.com/service/1"),
    ),
    new Promise((_, reject) =>
      setTimeout(() => reject(new Error("fetchWebContainer timed out")), 250),
    ),
  ]);

  assert.equal(result.response.status, 500);
  assert.equal(await result.response.text(), body);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
});


test("unsafe requests are never retried", async () => {
  const container = new FakeContainer([transientResponse()]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/login", { method: "POST" }),
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
  assert.deepEqual(container.forceReadinessChecks, [false]);
});


test("unsafe requests surface thrown failures without replaying", async () => {
  const error = new Error("container RPC unavailable");
  const container = new FakeContainer([error]);

  await assert.rejects(
    fetchWebContainer(
      container,
      new Request("https://ordinarium.com/login", { method: "POST" }),
      immediateRetries,
    ),
    error,
  );
  assert.equal(container.requests.length, 1);
});


test("OAuth callbacks do not replay recognized platform responses", async () => {
  const container = new FakeContainer([
    transientResponse(),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request(
      "https://ordinarium.com/integrations/pco/callback?code=once&state=valid",
    ),
    immediateRetries,
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
  assert.deepEqual(container.forceReadinessChecks, [false]);
});


test("encoded OAuth callback paths are not replayed", async () => {
  const container = new FakeContainer([
    transientResponse(),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request(
      "https://ordinarium.com/integrations/pco/call%62ack?code=once&state=valid",
    ),
    immediateRetries,
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
});


test("malformed encoded paths are conservatively not replayed", async () => {
  const container = new FakeContainer([
    transientResponse(),
    new Response("ready", { status: 200 }),
  ]);

  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/integrations/pco/call%FFback"),
    immediateRetries,
  );

  assert.equal(result.response.status, 500);
  assert.equal(result.retryOutcome, "none");
  assert.equal(result.attempts, 1);
  assert.equal(container.requests.length, 1);
});


test("OAuth callbacks surface thrown failures without replaying", async () => {
  const error = new Error("container RPC unavailable");
  const container = new FakeContainer([error]);

  await assert.rejects(
    fetchWebContainer(
      container,
      new Request(
        "https://ordinarium.com/integrations/pco/callback?code=once&state=valid",
      ),
      immediateRetries,
    ),
    error,
  );
  assert.equal(container.requests.length, 1);
});

test("disconnect during backoff stops further reads", async () => {
  const controller = new AbortController();
  const container = new FakeContainer([transientResponse()]);
  const result = await fetchWebContainer(container,
    new Request("https://example.org/", { signal: controller.signal }),
    { sleep: async () => controller.abort() },
  );
  assert.equal(container.requests.length, 1);
  assert.equal(result.response.status, 499);
  assert.equal(result.retryOutcome, "none");
});

test("only confirmed disconnects on replay-safe reads are quiet", async () => {
  for (const [method, path, quiet] of [
    ["GET", "/", true], ["HEAD", "/login", true],
    ["POST", "/services", false], ["GET", "/integrations/pco/callback", false],
  ]) {
    const controller = new AbortController();
    const request = new Request("https://example.org" + path, { method, signal: controller.signal });
    const pending = fetchWebContainer({
      async fetchWithReadiness() {
        controller.abort();
        throw new Error("disconnected");
      },
    }, request, immediateRetries);
    if (quiet) {
      const result = await pending;
      assert.equal(result.response.status, 499);
      assert.equal(result.retryOutcome, "none");
    } else {
      await assert.rejects(pending, /disconnected/);
    }
  }
});

test("upstream aborts on a connected homepage request still page", async () => {
  const container = new FakeContainer(Array(3).fill(new DOMException("timeout", "AbortError")));
  const result = await fetchWebContainer(container, new Request("https://example.org/"), immediateRetries);
  assert.equal(result.retryOutcome, "exhausted");
  assert.equal(result.response.status, 503);
});

test("GET/HEAD body errors are client failures and never retried", async () => {
  for (const method of ["GET", "HEAD"]) {
    const container = new FakeContainer([
      new TypeError("Request with a GET or HEAD method cannot have a body."),
    ]);
    const result = await fetchWebContainer(
      container,
      new Request("https://ordinarium.com/", { method }),
      { sleep: assert.fail },
    );
    assert.equal(result.retryOutcome, "rejected");
    assert.equal(result.response.status, 400);
    assert.equal(result.response.headers.has("retry-after"), false);
    assert.deepEqual(await result.response.json(), { error: "invalid_request_body" });
    assert.equal(container.requests.length, 1);
  }
});

test("unrelated RPC type errors still exhaust retries and surface as 503", async () => {
  const container = new FakeContainer(Array(3).fill(new TypeError("fetch failed")));
  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/"),
    immediateRetries,
  );
  assert.equal(result.retryOutcome, "exhausted");
  assert.equal(result.response.status, 503);
  assert.equal(container.requests.length, 3);
});

test("zero-length OAuth callbacks remain single-attempt requests", async () => {
  const container = new FakeContainer([transientResponse()]);
  const result = await fetchWebContainer(
    container,
    new Request("https://ordinarium.com/integrations/pco/callback?code=test", {
      headers: { "content-length": "0" },
    }),
    immediateRetries,
  );
  assert.equal(result.retryOutcome, "none");
  assert.equal(container.requests.length, 1);
  assert.equal(container.requests[0].headers.has("content-length"), false);
});
