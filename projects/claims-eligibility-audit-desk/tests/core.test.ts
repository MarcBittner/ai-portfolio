import assert from "node:assert/strict";
import { test } from "node:test";
import { append, list, verify } from "../src/audit";
import { openDb } from "../src/db";
import { Migration } from "../src/migration";
import { maskDob, maskName } from "../src/policy";
import { REPORTS, run, runSandboxed } from "../src/reports";
import { Session } from "../src/session";
import { AGENT_PROPOSALS, reviewSql } from "../src/sqlgate";

test("every report returns rows from the seeded data", () => {
  const db = openDb();
  for (const r of REPORTS) assert.ok(run(db, r.sql).rows.length > 0, r.id);
});

test("planted problems are found: no eligibility, missing auth, paid above allowed, duplicates", () => {
  const db = openDb();
  const bad = run(db, REPORTS.find((r) => r.id === "numbers-wrong")!.sql).rows.map((r) => r.problem);
  for (const p of ["paid > allowed", "duplicate"]) assert.ok(bad.includes(p), p);
  assert.ok(run(db, REPORTS.find((r) => r.id === "no-eligibility")!.sql).rows.length > 0);
  assert.ok(run(db, REPORTS.find((r) => r.id === "missing-auth")!.sql).rows.length > 0);
});

test("minimized views never expose a name or date of birth", () => {
  const db = openDb();
  const cols = Object.keys(run(db, "SELECT * FROM v_claims").rows[0]);
  assert.ok(!cols.includes("name") && !cols.includes("dob"));
  assert.equal(maskName("Maria Alvarez"), "M*** A.");
  assert.equal(maskDob("1971-04-12"), "1971-**-**");
});

test("expand/contract: cutover is refused until every member has a plan, then totals match", () => {
  const db = openDb();
  const m = new Migration(db);
  const paidBefore = m.parity();
  m.step("expand");
  m.step("backfill");
  m.step("backfill");
  m.step("backfill");
  assert.ok(m.unmatched().length > 0);
  assert.throws(() => m.step("cutover"), /refused/);
  m.step("resolve");
  assert.equal(m.unmatched().length, 0);
  m.step("cutover");
  assert.equal(m.parity().split(",").slice(0, 2).join(), paidBefore.split(",").slice(0, 2).join());
  const plans = run(db, "SELECT DISTINCT plan FROM v_claims").rows.length;
  assert.ok(plans <= 5, `plans collapsed to ${plans}`);
});

test("rollback returns readers to the old column; contract cannot be rolled back", () => {
  const db = openDb();
  const m = new Migration(db);
  m.step("expand");
  for (let i = 0; i < 3; i++) m.step("backfill");
  m.step("resolve");
  m.step("cutover");
  m.step("rollback");
  assert.equal(m.phase, "expanded");
  assert.equal(m.status().readsFrom, "members.plan_text (old)");
  for (let i = 0; i < 3; i++) m.step("backfill");
  m.step("resolve");
  m.step("cutover");
  m.step("contract");
  assert.deepEqual(m.allowed(), []);
  assert.throws(() => m.step("rollback"));
  assert.ok(run(db, "SELECT COUNT(*) AS n FROM v_claims WHERE plan IS NULL").rows[0].n === 0);
});

test("audit trail is hash chained and the database refuses edits", () => {
  const s = new Session(() => 1_700_000_000_000);
  s.audit("a", "billing_analyst", "x", "t", "d");
  s.audit("a", "billing_analyst", "y", "t", "d");
  assert.ok(verify(list(s.db)).ok);
  assert.throws(() => s.db.exec("UPDATE audit SET detail='z' WHERE seq=1"), /append-only/);
  assert.throws(() => s.db.exec("DELETE FROM audit"), /append-only/);
  const rows = list(s.db).map((r) => ({ ...r }));
  rows[0].detail = "forged";
  assert.deepEqual(verify(rows), { ok: false, brokenAt: 1 });
  append(s.db, 0, "a", "r", "z", "t", "d");
  assert.equal(list(s.db).length, 3);
});

test("three reveals by one user in ten minutes raise one alert with a runbook", () => {
  let now = 1_700_000_000_000;
  const s = new Session(() => now);
  s.noteReveal("pat");
  now += 60_000;
  s.noteReveal("pat");
  assert.equal(s.alerts.length, 0);
  now += 60_000;
  s.noteReveal("pat");
  s.noteReveal("pat");
  assert.equal(s.alerts.length, 1);
  assert.ok(s.alerts[0].runbook.length >= 3);
  now += 11 * 60_000;
  s.noteReveal("sam");
  assert.equal(s.alerts.length, 1);
});

test("SQL gate: the safe agent proposal passes, the three unsafe ones are stopped", () => {
  const verdicts = Object.fromEntries(AGENT_PROPOSALS.map((p) => [p.id, reviewSql(p.sql).ok]));
  assert.deepEqual(verdicts, { p1: true, p2: false, p3: false, p4: false });
  assert.ok(reviewSql("SELECT * FROM v_claims -- x").reasons.some((r) => r.includes("comments")));
  assert.ok(reviewSql("SELECT * FROM v_claims, members").reasons.length > 0);
});

test("sandbox has no base tables even if the gate were bypassed", () => {
  const db = openDb();
  assert.throws(() => runSandboxed(db, "SELECT name FROM members"));
  assert.ok(runSandboxed(db, AGENT_PROPOSALS[0].sql).rows.length > 0);
});
