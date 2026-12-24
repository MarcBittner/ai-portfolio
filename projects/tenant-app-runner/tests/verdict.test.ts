import assert from "node:assert/strict";
import { test } from "node:test";
import type { TenantStats } from "../src/load.js";
import { noisySummary, verdict } from "../src/verdict.js";

const stats = (s: Partial<TenantStats>): TenantStats => ({ sent: 80, outcomes: {}, okPct: 100, p50: 1, p95: 1, restarts: 0, timeStops: 0, ...s });

test("one sentence says what the shop lost", () => {
  assert.equal(verdict(stats({ okPct: 68.8 }), stats({})),
    "Without limits the shop lost 31% of its customers' requests. With limits it lost none.");
  assert.equal(verdict(stats({ okPct: 99.7 }), stats({ okPct: 98 })),
    "Without limits the shop lost less than 1% of its customers' requests. With limits it lost 2%.");
});

test("stops at the time limit are told apart from crashes", () => {
  assert.equal(noisySummary(stats({ outcomes: { ok: 20, timeout: 20 }, restarts: 20, timeStops: 20 })),
    "20 served, 20 timed out; stopped 20 times at its time limit");
  assert.equal(noisySummary(stats({ outcomes: { ok: 50 }, restarts: 3, timeStops: 1 })),
    "50 served; stopped 1 time at its time limit; crashed and restarted 2 times");
});
