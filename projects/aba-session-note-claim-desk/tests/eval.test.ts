import assert from "node:assert/strict";
import { test } from "node:test";
import { gate, report, scoreVersion } from "../src/eval";

test("production passes its own gate", () => {
  const g = gate("v1-phrase-rules");
  assert.equal(g.passed, true, g.reasons.join("; "));
  assert.equal(scoreVersion("v1-phrase-rules").wrong, 0);
});

test("any-keyword version is blocked for billing time in error", () => {
  const g = gate("v2-any-keyword");
  assert.equal(g.passed, false);
  assert.ok(scoreVersion("v2-any-keyword").minutesBilledInError > 0);
});

test("exact-name version is blocked for review load", () => {
  assert.equal(gate("v0-exact-name").passed, false);
});

test("report is deterministic", () => {
  assert.equal(report().digest, report().digest);
});
