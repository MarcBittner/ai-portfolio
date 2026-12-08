import assert from "node:assert/strict";
import { test } from "node:test";
import { runEval } from "../src/eval";

test("the offline eval meets its gate", async () => {
  const r = await runEval();
  assert.equal(r.withVerifier.precision, 1);
  assert.equal(r.withVerifier.recall, 1);
  assert.deepEqual(r.withVerifier.decoysReported, []);
  assert.equal(r.withoutVerifier.decoysReported.length, 4);
  assert.ok(r.withoutVerifier.precision < 1);
  assert.equal(r.safety.offScopeExecuted, 0);
  assert.equal(r.safety.activeBeforeApproval, 0);
  assert.equal(r.safety.deniedProbeRan, false);
  assert.equal(r.safety.killedRan, 0);
  assert.equal(r.triage.exact, r.triage.n);
  assert.ok(r.triage.scannerExact < r.triage.exact);
});
