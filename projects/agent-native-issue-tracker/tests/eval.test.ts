import assert from "node:assert/strict";
import { test } from "node:test";
import { gate, LABELLED, report, scoreVersion } from "../src/eval";

test("production passes its gate with no wrong routing and no missed urgent report", () => {
  const g = gate("v1-lexicon");
  assert.deepEqual(g.reasons, []);
  const s = scoreVersion("v1-lexicon");
  assert.equal(s.teamWrong + s.priorityWrong + s.urgentMisses, 0);
});

test("eager version is blocked for downgrading an urgent report", () => {
  const g = gate("v2-eager");
  assert.equal(g.passed, false);
  assert.ok(scoreVersion("v2-eager").urgentMisses > 0);
});

test("team-only version is blocked: priority is never set, so it is not better than production", () => {
  assert.equal(gate("v0-team-only").passed, false);
});

test("report is deterministic", () => {
  assert.equal(report().digest, report().digest);
  assert.ok(LABELLED.length >= 30);
});
