import test from "node:test";
import assert from "node:assert/strict";
import { computeStatus, measureText } from "./rules";

test("R1 uses the inclusive threshold and only the secret mode shifts its edge", () => {
  assert.equal(computeStatus({ label: "neg", conf_pct: 79, L: 6 }, false), "WARN");
  assert.equal(computeStatus({ label: "neg", conf_pct: 80, L: 6 }, false), "ALERT");
  assert.equal(computeStatus({ label: "neg", conf_pct: 81, L: 6 }, false), "ALERT");
  assert.equal(computeStatus({ label: "neg", conf_pct: 80, L: 6 }, true), "WARN");
});

test("R2 always warns and R3 switches at 50", () => {
  assert.equal(computeStatus({ label: "q", conf_pct: 0, L: 9 }, false), "WARN");
  assert.equal(computeStatus({ label: "q", conf_pct: 100, L: 9 }, false), "WARN");
  assert.equal(computeStatus({ label: "pos", conf_pct: 49, L: 6 }, false), "WARN");
  assert.equal(computeStatus({ label: "neu", conf_pct: 50, L: 6 }, false), "OK");
  assert.equal(computeStatus({ label: "pos", conf_pct: 51, L: 6 }, true), "OK");
  assert.equal(computeStatus({ label: "pos", conf_pct: 50, L: 6 }, true), "WARN");
});

test("R4 and G7 give invalid the highest priority", () => {
  assert.equal(computeStatus({ label: "neg", conf_pct: 95, L: 2 }, false), "INVALID");
  assert.equal(computeStatus({ label: "xx", conf_pct: 90, L: 6 }, false), "INVALID");
  assert.equal(computeStatus({ label: "neg", conf_pct: 95, L: 3 }, false), "ALERT");
});

test("the default rules mode is captured from BUG_MODE at startup", () => {
  const expected = process.env.BUG_MODE === "1" ? "WARN" : "ALERT";
  assert.equal(computeStatus({ label: "neg", conf_pct: 80, L: 6 }), expected);
});

test("length uses Unicode code points after removing the mock prefix", () => {
  assert.deepEqual(measureText("  [[neg:80]] ดีๆ  "), { normalized: "ดีๆ", charLen: 3 });
  assert.deepEqual(measureText("[[neg:80]]"), { normalized: "", charLen: 0 });
});
