import assert from "node:assert/strict";
import { test } from "node:test";
import { audit, auditFile, olderThan, secretsUsed } from "../src/server/audit.js";
import { SEED_ADVISORIES, seedApps } from "../src/server/seed.js";
import { deploy, Refused, REVIEWERS, signOff, stage } from "../src/server/workflow.js";

const apps = seedApps(new Date("2026-01-01"));
const app = (id: string) => apps.find((a) => a.id === id)!;
const rules = (path: string, text: string) => auditFile(path, text, SEED_ADVISORIES).map((f) => f.rule);

test("each kind of finding is caught in the sample apps", () => {
  const found = new Set(apps.flatMap((a) => audit(a.files, SEED_ADVISORIES).map((f) => f.rule)));
  for (const r of ["missing-auth", "no-owner-check", "open-table", "sql-injection", "hardcoded-secret", "secret-in-browser",
    "unknown-package", "vulnerable-package", "all-columns", "no-tests", "no-readme"]) assert.ok(found.has(r), r);
});

test("prepared fixes clear every blocking finding", () => {
  for (const a of apps.filter((a) => Object.keys(a.fixes).length && a.id !== "clips")) {
    assert.deepEqual(audit({ ...a.files, ...a.fixes }, SEED_ADVISORIES).filter((f) => f.blocking), [], a.id);
  }
});

test("look-alikes are not flagged", () => {
  assert.deepEqual(rules("api/a.ts", 'export default async function h(req) { await requireUser(req); return db.query("select 1 where id = $1", [req.query.id]); }'), []);
  assert.deepEqual(rules("api/a.ts", "const msg = `Select a file named ${name}`;"), []);
  assert.deepEqual(rules("db/a.sql", "create table t (id int);\nalter table t enable row level security;"), []);
  assert.deepEqual(rules("db/a.sql", "create policy p on t using (true);"), ["open-policy"]);
  assert.equal(olderThan("^4.17.21", "4.17.21"), false);
  assert.equal(olderThan("4.9.0", "4.17.0"), true);
});

test("a builder cannot sign off their own app, and a change voids a sign-off", () => {
  const ready = app("schedule");
  assert.throws(() => signOff(ready, ready.builder, [], new Date()), /own release/);
  assert.throws(() => signOff(app("payouts"), REVIEWERS[0]!, [], new Date()), /blocking/);
  assert.throws(() => deploy(ready, [], new Date()), /nobody has signed/);
  const signed = signOff(ready, REVIEWERS[0]!, [], new Date());
  assert.equal(stage(signed, []), "Signed off");
  const edited = { ...signed, files: { ...signed.files, "README.md": "changed" } };
  assert.throws(() => deploy(edited, [], new Date()), Refused);
});

test("deploy grants only the secrets the code reads", () => {
  const ready = app("schedule");
  const out = deploy(signOff(ready, REVIEWERS[0]!, [], new Date()), [], new Date());
  assert.deepEqual(secretsUsed(ready.files), ["CALENDAR_TOKEN"]);
  assert.deepEqual(out.app.live!.secrets, ["CALENDAR_TOKEN"]);
  assert.deepEqual(out.removed, ["PAYROLL_API_KEY"]);
});
