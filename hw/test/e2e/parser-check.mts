import assert from "node:assert/strict";
import { parseAnswer } from "../../app/web/lib/answer.ts";

function completion(content: string, label: string, probability = 0.805, includeLogprobs = true) {
  const logprobs = includeLogprobs ? { content: [
    { token: '{"label":"', logprob: 0 },
    { token: label, logprob: Math.log(probability) },
    { token: '"}', logprob: 0 },
  ] } : { content: null };
  return { choices: [{ message: { content }, logprobs }], usage: { completion_tokens: 4 } };
}

assert.equal(parseAnswer(completion('{"label":"neg"}', "neg"))?.label, "neg");
assert.equal(parseAnswer(completion("```json\n{\"label\":\"pos\"}\n```", "pos"))?.label, "pos");
assert.equal(parseAnswer(completion('{"label":"other"}', "other", 0.575))?.conf_pct, 57);
assert.equal(parseAnswer(completion('{"label":"neu"}', "neu", Math.exp(Math.log(0.57))))?.conf_pct, 57);
assert.equal(parseAnswer(completion("not json", "", 0.9)), null);
assert.equal(parseAnswer(completion('{"other":"x"}', "x")), null);
assert.equal(parseAnswer(completion('{"label":2}', "2")), null);
assert.equal(parseAnswer(completion('{"label":"neg"}', "neg", 0.805, false)), null);
console.log("PASS parseAnswer: valid/fenced/unknown labels, malformed/missing/non-string answer, missing logprobs, conf rounding 0.57");
