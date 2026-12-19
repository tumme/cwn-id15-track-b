import test from "node:test";
import assert from "node:assert/strict";
import { urgentLimitExceeded } from "./admission";

test("G3 accepts five urgent rows unless the selected edge bug is enabled", () => {
  assert.equal(urgentLimitExceeded(4, true, false), false);
  assert.equal(urgentLimitExceeded(5, true, false), false);
  assert.equal(urgentLimitExceeded(5, true, true), true);
  assert.equal(urgentLimitExceeded(6, true, false), true);
  assert.equal(urgentLimitExceeded(6, true, true), true);
  assert.equal(urgentLimitExceeded(30, false, true), false);
});
