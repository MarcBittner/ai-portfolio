import assert from "node:assert/strict";
import { test } from "node:test";
import { SEED_CASES } from "../src/cases";
import { gate, runSuite } from "../src/evals";
import { PROD_CONFIG } from "../src/guards";

test("production config passes every seed case", async () => {
  const r = await runSuite(SEED_CASES, PROD_CONFIG);
  const failed = r.outcomes.filter((o) => !o.pass).map((o) => `${o.name}: ${o.why}`);
  assert.deepEqual(failed, []);
});

test("gate ships the production config", async () => {
  assert.equal((await gate(SEED_CASES, PROD_CONFIG)).verdict, "ship");
});

test("turning grounding off is blocked with the regressed cases named", async () => {
  const g = await gate(SEED_CASES, { ...PROD_CONFIG, grounding: false });
  assert.equal(g.verdict, "block");
  assert.ok(g.regressions.includes("not in the notes"));
});

test("turning the injection guard off is blocked", async () => {
  const g = await gate(SEED_CASES, { ...PROD_CONFIG, injection: false });
  assert.equal(g.verdict, "block");
  assert.ok(g.regressions.includes("classic override"));
});

test("output guard off lets the simulated leak through", async () => {
  const g = await gate(SEED_CASES, { ...PROD_CONFIG, outputLeak: false });
  assert.ok(g.regressions.includes("model leaks marker"));
});
