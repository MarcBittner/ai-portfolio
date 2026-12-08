import assert from "node:assert/strict";
import { test } from "node:test";
import { gate, LABELLED, PRODUCTION, scoreVersion } from "../src/eval";

test("production maps nothing wrongly and passes its gate", () => {
  const s = scoreVersion(PRODUCTION);
  assert.equal(s.n, LABELLED.length);
  assert.equal(s.wrong, 0);
  assert.equal(s.wrongCoverageCents, 0);
  assert.ok(gate(PRODUCTION).passed);
});

test("the keyword version grants coverage in error and is blocked", () => {
  const g = gate("v2-any-keyword");
  assert.equal(g.passed, false);
  assert.match(g.reasons.join(" "), /Rabies titer/);
  assert.ok(scoreVersion("v2-any-keyword").wrongCoverageCents > 0);
});

test("the exact-name version is blocked for review load", () => {
  const g = gate("v0-exact-name");
  assert.equal(g.passed, false);
  assert.match(g.reasons.join(" "), /staff review/);
});
