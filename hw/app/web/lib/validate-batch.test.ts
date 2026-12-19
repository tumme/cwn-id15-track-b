import test from "node:test";
import assert from "node:assert/strict";
import { splitBatchText, validateBatch } from "./validate-batch";

test("batch splitting ignores one final newline but keeps real blank rows", () => {
  assert.deepEqual(splitBatchText(""), []);
  assert.deepEqual(splitBatchText("first\r\nsecond\r"), ["first", "second"]);
  assert.deepEqual(splitBatchText("first\n"), ["first"]);
  assert.deepEqual(splitBatchText("\n"), [""]);
  assert.deepEqual(splitBatchText("first\n\n"), ["first", ""]);
});

test("G1 and G2 validate the entire batch before admission", () => {
  assert.equal(validateBatch("").ok, false);
  assert.deepEqual(validateBatch("\n"), {
    ok: false,
    code: "G2",
    message: "มีบรรทัดว่างที่บรรทัด 1 กรุณาลบบรรทัดว่างแล้วส่งใหม่",
    line: 1,
  });
  assert.equal(validateBatch(`${"ก".repeat(500)}`).ok, true);
  assert.equal(validateBatch(`${"ก".repeat(501)}`).ok, false);
});
