import assert from "node:assert/strict";
import { test } from "node:test";
import { runEval } from "../src/eval";

test("offline eval has zero wrong outcomes in every class", async () => {
  const r = await runEval(6);
  assert.equal(r.total.wrong, 0, r.cases.filter((c) => c.outcome !== "pass").map((c) => `${c.cls}#${c.seed} ${c.detail}`).join("\n"));
  assert.equal(r.perClass.length, 9);
});
