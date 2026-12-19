import assert from "node:assert/strict";
import { afterEach, beforeEach, mock, test } from "node:test";
import { AI_TIMEOUT_MS, callAi, failureOutcome, type FetchLike } from "./ai-call";

// TC-RETRY-02 (G5): responses at 59 s / 60 s are accepted, 61 s times out,
// and answer=null on three attempts ends as ERROR.

function completion(label: string | null, probability = 0.905): unknown {
  return {
    choices: [{
      message: { content: JSON.stringify({ label }) },
      logprobs: { content: [
        { token: '{"label":"', logprob: 0 },
        { token: String(label), logprob: Math.log(probability) },
        { token: '"}', logprob: 0 },
      ] },
    }],
  };
}

/** Fake upstream that replies after `delayMs` unless the caller aborts first. */
function slowFetch(delayMs: number, body: unknown): FetchLike {
  return (_input, init) => new Promise<Response>((resolve, reject) => {
    const timer = setTimeout(() => resolve(new Response(JSON.stringify(body), {
      status: 200, headers: { "content-type": "application/json", "x-upstream": "mock-ai-0:8001" },
    })), delayMs);
    init.signal?.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(new DOMException("The operation was aborted.", "AbortError"));
    });
  });
}

async function callAfter(delaySeconds: number, body: unknown = completion("neg")) {
  const pending = callAi({ id: "1", text: "[[neg:90]] สินค้าชำรุด", attempts: 1 }, slowFetch(delaySeconds * 1000, body));
  mock.timers.tick(61_000);
  return pending;
}

beforeEach(() => mock.timers.enable({ apis: ["setTimeout"] }));
afterEach(() => mock.timers.reset());

test("timeout budget sits between 60 s and 61 s", () => {
  assert.ok(AI_TIMEOUT_MS >= 60_000 && AI_TIMEOUT_MS < 61_000);
});

for (const seconds of [59, 60]) {
  test(`response at ${seconds} s is accepted`, async () => {
    const result = await callAfter(seconds);
    assert.equal(result.status, 200);
    assert.equal(result.error, null);
    assert.equal(result.answer?.label, "neg");
    assert.equal(result.answer?.conf_pct, 90);
  });
}

test("response at 61 s is aborted as timeout", async () => {
  const result = await callAfter(61);
  assert.equal(result.status, 0);
  assert.equal(result.answer, null);
  assert.equal(result.error, "timeout");
});

test("answer=null three times ends as ERROR after the 3rd attempt", async () => {
  const outcomes: string[] = [];
  for (let attempts = 1; attempts <= 3; attempts += 1) {
    const pending = callAi({ id: "2", text: "[[neu:90]] สอบถาม", attempts }, slowFetch(10, completion(null)));
    mock.timers.tick(10);
    const result = await pending;
    assert.equal(result.status, 200);
    assert.equal(result.answer, null);
    assert.equal(result.error, "invalid_model_answer");
    outcomes.push(failureOutcome(attempts));
  }
  assert.deepEqual(outcomes, ["QUEUED", "QUEUED", "ERROR"]);
});
