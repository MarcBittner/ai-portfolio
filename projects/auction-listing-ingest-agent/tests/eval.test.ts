import assert from "node:assert/strict";
import { test } from "node:test";
import { runEval } from "../src/eval";

test("eval: no wrong heals, every class covered, dedupe clean", async () => {
  const r = await runEval();
  assert.equal(r.total.wrong, 0, JSON.stringify(r.cases.filter((c) => c.outcome === "wrong")));
  assert.equal(r.dedupe.falseMerges, 0);
  assert.equal(r.dedupe.missedMerges, 0);
  const failing = r.cases.filter((c) => !c.pass);
  assert.deepEqual(failing, []);
  assert.equal(r.perClass.length, 9);
});

test("eval is deterministic", async () => {
  assert.deepEqual(await runEval(), await runEval());
});
