import assert from "node:assert/strict";
import { test } from "node:test";
import { ruleLimits } from "../src/limits.js";
import { runLoad } from "../src/load.js";
import { Sandbox } from "../src/runner.js";

test("a request over its time limit is killed and the process comes back", async (t) => {
  const box = new Sandbox({ ...ruleLimits("cpu"), timeoutMs: 100 });
  t.after(() => box.close());
  await box.whenReady();
  assert.equal(await box.call("product-search", 1), "timeout");
  assert.equal(await box.call("product-search", 0), "ok");
  assert.equal(box.restarts, 1);
  assert.equal(box.timeStops, 1);
});

test("an app over its memory limit crashes only its own process", async () => {
  const r = await runLoad("report-export", 15, ruleLimits("memory"), 3000);
  assert.ok(r.noisy.restarts >= 1, "memory cap never hit");
  assert.equal(r.neighbor.restarts, 0);
  assert.equal(r.neighbor.okPct, 100);
});

test("a flood is rate limited", async () => {
  const r = await runLoad("webhook-receiver", 100, ruleLimits("traffic"), 1500);
  assert.ok((r.noisy.outcomes.rate_limited ?? 0) > 0);
  assert.equal(r.neighbor.okPct, 100);
});
