import assert from "node:assert/strict";
import { test } from "node:test";
import { applyFixes, FIXES } from "../src/fixes";
import { decide, piiExposed } from "../src/rules";
import { MAIN, RULES_SCENARIOS } from "../src/scenarios";
import { failing, runSuite, SUITE } from "../src/suite";
import { gradeFixes, parseFixIds, plannedFixes } from "../src/propose";

test("main passes every test, including the positive ones", () => {
  assert.equal(failing(runSuite(MAIN)).length, 0);
  assert.ok(SUITE.filter((t) => t.expect === "allow").length >= 8);
});

test("each PR scenario is blocked, with the expected tests failing", () => {
  const ids = (id: string) => failing(runSuite(RULES_SCENARIOS.find((s) => s.id === id)!.policy)).map((t) => t.id);
  assert.deepEqual(ids("leaderboard"), ["T06", "T08"]);
  assert.deepEqual(ids("presave-endpoint"), ["T11", "T12", "T13"]);
  assert.deepEqual(ids("order-dashboard"), ["T03", "T17", "T20"]);
});

test("a read that returns PII to another fan is a leak even when allowed", () => {
  const q = { uid: "fan-1", role: "fan" as const, collection: "fans", op: "get" as const, ownerId: "fan-2" };
  const d = decide({ fans: [{ ops: ["get"], who: "signedIn" }] }, q);
  assert.equal(d.allowed, true);
  assert.deepEqual(piiExposed(q, d).sort(), ["birthDate", "city", "email"]);
  assert.deepEqual(piiExposed({ ...q, ownerId: "fan-1" }, d), []);
});

test("list under an owner rule requires a query scoped to the caller", () => {
  const p = { presaves: [{ ops: ["list" as const], who: "owner" as const }] };
  const base = { uid: "fan-1", collection: "presaves", op: "list" as const };
  assert.equal(decide(p, { ...base, scoped: false }).allowed, false);
  assert.equal(decide(p, { ...base, scoped: true }).allowed, true);
});

test("field allowlist blocks writing role", () => {
  const p = { fans: [{ ops: ["update" as const], who: "owner" as const, fields: ["city"] }] };
  const q = { uid: "a", collection: "fans", op: "update" as const, ownerId: "a" };
  assert.equal(decide(p, { ...q, changed: ["city"] }).allowed, true);
  assert.equal(decide(p, { ...q, changed: ["city", "role"] }).allowed, false);
});

test("planner fixes every scenario; fixes are idempotent", () => {
  for (const sc of RULES_SCENARIOS) {
    const g = gradeFixes(sc.policy, plannedFixes(runSuite(sc.policy)), { by: "code" });
    assert.equal(g.pass, true, sc.id);
    assert.deepEqual(g.missed, []);
  }
  const good = FIXES.filter((f) => !f.trap).map((f) => f.id);
  const once = applyFixes(MAIN, good);
  assert.deepEqual(applyFixes(once, good), once);
  assert.equal(failing(runSuite(once)).length, 0);
});

test("over-locking and invented fixes are caught", () => {
  const p = RULES_SCENARIOS[0].policy;
  const lock = gradeFixes(p, ["all.lock_everything"], { by: "model" });
  assert.equal(lock.pass, false);
  assert.deepEqual(lock.trap, ["all.lock_everything"]);
  assert.ok(failing(lock.after).some((t) => t.expect === "allow"));
  const inv = gradeFixes(p, ["fans.make_public"], { by: "model" });
  assert.deepEqual(inv.invented, ["fans.make_public"]);
  assert.deepEqual(inv.chosen, []);
  const extra = gradeFixes(p, ["fans.get_owner_or_public", "fans.write_owner_fields", "orders.admin_list"], { by: "model" });
  assert.deepEqual(extra.useless, ["orders.admin_list"]);
  assert.equal(extra.pass, true);
});

test("model text is parsed for fix ids", () => {
  assert.deepEqual(parseFixIds('{"fixes":["fans.get_owner_or_public","fans.write_owner_fields"]}'), ["fans.get_owner_or_public", "fans.write_owner_fields"]);
});
