import test from "node:test";
import assert from "node:assert/strict";
import { makeMarket, runDispatch, sweepSeeds, review, STRATEGIES, acceptProbability } from "../src/sim.js";

test("same seed gives the same market and the same result", () => {
  const a = runDispatch(makeMarket({ seed: 3 }), STRATEGIES.tuned);
  const b = runDispatch(makeMarket({ seed: 3 }), STRATEGIES.tuned);
  assert.deepEqual(a, b);
});

test("offers to one worker are never above the cap", () => {
  const r = runDispatch(makeMarket({ seed: 5 }), { ...STRATEGIES.tuned, offerCap: 2 });
  assert.ok(r.maxOffersPerWorker <= 2);
});

test("tuned dispatch fills more shifts with fewer offers than the nearest-6 broadcast", () => {
  const s = sweepSeeds(STRATEGIES.tuned);
  assert.ok(s.candidate - s.baseline >= 0.03, JSON.stringify(s));
  const m = makeMarket({ seed: 7 });
  assert.ok(runDispatch(m, STRATEGIES.tuned).offersPerCovered < runDispatch(m, STRATEGIES.baseline).offersPerCovered);
});

test("recent offers lower a worker's chance of accepting", () => {
  const m = makeMarket({ seed: 1 });
  const w = m.workers[0], s = m.shifts[0];
  assert.ok(acceptProbability(w, s, 4) < acceptProbability(w, s, 0));
});

test("review fails a configuration that over-offers one worker", () => {
  const m = makeMarket({ seed: 7 });
  const cfg = { ...STRATEGIES.tuned, offerCap: 12, waveSize: 8, waves: 5 };
  const rv = review(runDispatch(m, cfg), sweepSeeds(cfg), runDispatch(m, STRATEGIES.baseline));
  assert.equal(rv.ready, false);
  assert.ok(rv.checks.some((c) => c.id === "fatigue" && !c.pass));
});
