import assert from "node:assert/strict";
import { test } from "node:test";
import { audit, summarize } from "../src/audit";
import { CLAIMS, MINUTES_ON_RECORD } from "../src/data";
import { Platform } from "../src/platform";
import { Release } from "../src/release";

test("audit flags the four planted problems and not clean claims", () => {
  const f = audit(CLAIMS, MINUTES_ON_RECORD);
  assert.deepEqual(f.map((x) => `${x.claimId}:${x.rule}`).sort(), ["C-1002:duplicate", "C-1003:level-vs-time", "C-1004:unbundling", "C-1006:units"]);
  assert.equal(f.find((x) => x.claimId === "C-1004")!.amountAtRisk, 45);
  assert.equal(f.find((x) => x.claimId === "C-1006")!.amountAtRisk, 63.33);
});

test("nothing is recoverable until a reviewer upholds", () => {
  const f = audit(CLAIMS, MINUTES_ON_RECORD);
  assert.equal(summarize(f, []).recoverable, 0);
  assert.equal(summarize(f, [{ claimId: "C-1002", decision: "uphold", by: "r" }]).recoverable, 140);
  assert.equal(summarize(f, [{ claimId: "C-1002", decision: "release", by: "r" }]).recoverable, 0);
});

test("platform records a gap once instead of reading around it", () => {
  const p = new Platform();
  assert.ok("gap" in (p.query("claims.line", ["networkStatus"]) as object));
  p.query("claims.line", ["networkStatus"]);
  assert.equal(p.gaps.length, 1);
});

test("a regressing version halts at 25% and rolls back; a good one goes live", () => {
  const r = new Release();
  r.start("v1.5.0");
  assert.equal(r.advance().status, "in-progress");
  assert.equal(r.advance().status, "halted");
  assert.throws(() => r.advance());
  assert.equal(r.rollback().status, "rolled-back");
  assert.equal(r.live, "v1.4.0");
  r.start("v1.5.1");
  r.advance(); r.advance();
  assert.equal(r.advance().status, "healthy");
  assert.equal(r.live, "v1.5.1");
});
