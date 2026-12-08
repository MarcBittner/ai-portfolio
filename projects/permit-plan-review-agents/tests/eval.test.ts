import assert from "node:assert/strict";
import { test } from "node:test";
import { report, total } from "../src/eval";

test("every offline evaluation case passes", async () => {
  const r = await report();
  const bad = r.flatMap((c) => c.failures);
  assert.deepEqual(bad, []);
  assert.ok(total(r).cases >= 35);
});
