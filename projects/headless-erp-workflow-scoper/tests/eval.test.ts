import { test } from "node:test";
import assert from "node:assert/strict";
import { runEval } from "../src/eval";

test("offline eval meets the gate", async () => {
  const r = await runEval();
  assert.ok(r.f1 >= 0.8, `f1 ${r.f1}`);
  assert.ok(r.model.every((m) => m.pass));
});
