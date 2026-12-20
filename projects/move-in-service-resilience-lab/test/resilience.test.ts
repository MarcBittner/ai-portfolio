import { test } from "node:test";
import assert from "node:assert/strict";
import { Breaker, Bulkhead, TimeoutError, percentile, sleep, withTimeout } from "../src/resilience.ts";

test("breaker opens after threshold, skips calls, half-opens after cooldown", () => {
  let t = 0;
  const b = new Breaker(3, 100, () => t);
  for (let i = 0; i < 2; i++) b.onFailure();
  assert.equal(b.state, "closed");
  b.onFailure();
  assert.equal(b.state, "open");
  assert.equal(b.trips, 1);
  assert.equal(b.allow(), false);
  assert.equal(b.shortCircuited, 1);
  t = 150;
  assert.equal(b.allow(), true);
  assert.equal(b.state, "half-open");
  assert.equal(b.allow(), false);
  b.onSuccess();
  assert.equal(b.state, "closed");
});

test("a failed half-open probe reopens without counting a second trip as closed", () => {
  let t = 0;
  const b = new Breaker(1, 50, () => t);
  b.onFailure();
  t = 60;
  b.allow();
  b.onFailure();
  assert.equal(b.state, "open");
  assert.equal(b.allow(), false);
});

test("bulkhead never exceeds its limit and drains the queue", async () => {
  const h = new Bulkhead(3);
  let running = 0;
  let max = 0;
  await Promise.all(
    Array.from({ length: 12 }, () =>
      h.run(async () => {
        running++;
        max = Math.max(max, running);
        await sleep(5);
        running--;
      }),
    ),
  );
  assert.equal(max, 3);
  assert.equal(h.peak, 3);
  assert.equal(h.inFlight, 0);
});

test("withTimeout rejects slow calls and passes fast ones", async () => {
  await assert.rejects(withTimeout(sleep(50), 5), TimeoutError);
  assert.equal(await withTimeout(Promise.resolve(7), 50), 7);
});

test("percentile uses nearest rank", () => {
  const v = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100];
  assert.equal(percentile(v, 0.5), 50);
  assert.equal(percentile(v, 0.95), 100);
  assert.equal(percentile([], 0.95), 0);
});
