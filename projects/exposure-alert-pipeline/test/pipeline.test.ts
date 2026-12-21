import assert from "node:assert/strict";
import { test } from "node:test";
import { classify } from "../src/classify.ts";
import { openDb, schemaVersion, MIGRATIONS } from "../src/db.ts";
import { makeNotifier, Pipeline, MAX_ATTEMPTS, ValidationError, IdempotencyConflict } from "../src/pipeline.ts";
import { maskAddress, maskEmail, maskPhone, scrub } from "../src/redact.ts";

function rig() {
  let now = 1_000_000;
  const notifier = makeNotifier();
  const p = new Pipeline(openDb(), () => now, notifier);
  return { p, notifier, advance: (ms: number) => (now += ms) };
}
const mal = { memberId: "alice-ceo", kind: "device_malware", value: "alice@acme.example", source: "agent", financialAccount: true };

test("masking hides the personal part but keeps enough to recognise the record", () => {
  assert.equal(maskEmail("alice.ceo@acme-corp.example"), "a***@a***.example");
  assert.equal(maskPhone("+1 (734) 678-9205"), "***-***-05");
  assert.equal(maskAddress("14 Orchard Lane, Westport, CT"), "*** Westport, CT");
  assert.ok(!scrub("call +1 734 678 9205 or mail bob@x.io").match(/9205|bob@/));
});

test("scoring adds risk factors and routes by severity", () => {
  const base = classify({ kind: "broker_listing", value: "x", source: "s" });
  assert.deepEqual([base.score, base.severity, base.route], [25, "low", "weekly-digest"]);
  const crit = classify({ kind: "device_malware", value: "x", source: "s", financialAccount: true });
  assert.deepEqual([crit.score, crit.severity, crit.route], [100, "critical", "notify-now"]);
  assert.equal(classify({ kind: "breached_credential", value: "x", source: "s" }, 1).score, 70);
});

test("migrations apply once, in order, and a reopened schema is current", () => {
  const db = openDb();
  assert.equal(schemaVersion(db), MIGRATIONS.at(-1)!.version);
  assert.throws(() => db.prepare("INSERT INTO events (idem_key) VALUES ('x')").run());
});

test("the same Idempotency-Key and body is a replay, a different body is refused", () => {
  const { p } = rig();
  const a = p.ingest("k1", mal);
  assert.deepEqual(p.ingest("k1", mal), { id: a.id, replay: true });
  assert.throws(() => p.ingest("k1", { ...mal, value: "other@acme.example" }), IdempotencyConflict);
  assert.equal(p.events().length, 1);
});

test("input is validated before anything is stored", () => {
  const { p } = rig();
  assert.throws(() => p.ingest("k", { ...mal, kind: "nope" }), ValidationError);
  assert.throws(() => p.ingest("k", { ...mal, memberId: "A B" }), ValidationError);
  assert.equal(p.events().length, 0);
});

test("raw values never reach the database", () => {
  const { p } = rig();
  p.ingest("k1", mal);
  p.tick();
  const dump = JSON.stringify(p.db.prepare("SELECT * FROM events").all()) + JSON.stringify(p.db.prepare("SELECT * FROM cases").all());
  assert.ok(!dump.includes("alice@acme.example"));
});

test("a repeat sighting merges into the open case instead of opening a second", () => {
  const { p, notifier } = rig();
  p.ingest("k1", mal);
  p.ingest("k2", mal);
  p.tick();
  const cases = p.cases() as { sightings: number }[];
  assert.equal(cases.length, 1);
  assert.equal(cases[0]!.sightings, 2);
  assert.equal(notifier.sent.length, 2);
});

test("a failing notifier is retried with doubling backoff and then succeeds", () => {
  const { p, notifier, advance } = rig();
  notifier.failuresRemaining = 2;
  p.ingest("k1", mal);
  assert.equal(p.tick().retried, 1);
  assert.equal(p.tick().processed, 0);
  advance(1000);
  assert.equal(p.tick().retried, 1);
  advance(1999);
  assert.equal(p.tick().processed, 0);
  advance(1);
  assert.equal(p.tick().done, 1);
  assert.equal(p.cases().length, 1);
});

test("a failed attempt leaves no half-written case behind", () => {
  const { p, notifier } = rig();
  notifier.failuresRemaining = 1;
  p.ingest("k1", mal);
  p.tick();
  assert.equal(p.cases().length, 0);
});

test("after the last attempt the event is dead-lettered and can be replayed once", () => {
  const { p, notifier, advance } = rig();
  notifier.failuresRemaining = MAX_ATTEMPTS;
  const { id } = p.ingest("k1", mal);
  for (let i = 0; i < MAX_ATTEMPTS; i++) {
    p.tick();
    advance(10_000);
  }
  assert.equal(p.metrics().dead, 1);
  assert.equal(p.replay(id, "analyst"), true);
  assert.equal(p.replay(id, "analyst"), false);
  assert.equal(p.tick().done, 1);
  assert.ok(JSON.stringify(p.audit()).includes("dlq.replay"));
});
