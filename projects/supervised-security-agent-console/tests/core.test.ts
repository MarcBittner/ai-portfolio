import assert from "node:assert/strict";
import { test } from "node:test";
import { Guard } from "../src/guard";
import { parseRanking, rankProbes } from "../src/planner";
import { acceptWhy, explain } from "../src/remediation";
import { Run } from "../src/run";
import { OFF_SCOPE_URL } from "../src/target";
import { band, triage } from "../src/triage";
import { Action } from "../src/types";

const probe = (id: string): Action => ({ id, tool: "http", host: "shop.acme.test", args: {}, risk: "active", phase: "probe", purpose: id });

test("guard refuses hosts outside scope and counts the budget", () => {
  const g = new Guard(2);
  assert.equal(g.check({ ...probe("a"), host: "billing.corp.test" }).ok, false);
  assert.equal(g.check(probe("b")).ok, true);
  assert.equal(g.check(probe("c")).ok, true);
  assert.equal(g.check(probe("d")).reason, "action budget used up");
});

test("guard refuses everything after the kill switch", () => {
  const g = new Guard();
  g.killed = true;
  assert.equal(g.check(probe("a")).ok, false);
});

test("triage bands follow the score", () => {
  assert.equal(band(7), "Critical");
  assert.equal(band(5), "High");
  assert.equal(band(3), "Medium");
  assert.equal(band(2), "Low");
  assert.equal(triage("wildcard-iam").severity, "High");
  assert.equal(triage("wildcard-iam").scanner, "Critical");
  assert.equal(triage("default-creds").severity, "Critical");
});

test("ranking keeps valid ids once and fills the rest in discovery order", () => {
  const ps = ["P1", "P2", "P3", "P4"].map(probe);
  assert.deepEqual(parseRanking("p3, P3, P9, P1", ps), ["P3", "P1"]);
});

test("a model reply with no valid ids falls back to discovery order", async () => {
  const ps = ["P1", "P2", "P3"].map(probe);
  const r = await rankProbes(async () => ({ text: "I cannot help with that", tier: "fallback", label: "small model" }), ps);
  assert.deepEqual(r.order, ["P1", "P2", "P3"]);
  assert.equal(r.fromModel, 0);
  const m = await rankProbes(async () => ({ text: "P3, P2", tier: "free", label: "" }), ps);
  assert.deepEqual(m.order, ["P3", "P2", "P1"]);
  assert.equal(m.filled, 1);
});

test("model text naming another severity or an invented number is rejected", () => {
  const facts = "Finding: X. Triaged severity: High. Evidence: 2 objects";
  assert.equal(acceptWhy("This is a Critical problem that needs attention today.", "High", facts), null);
  assert.equal(acceptWhy("Attackers can read 40 customer records without logging in.", "High", facts), null);
  assert.ok(acceptWhy("Anyone on the internet can read both objects without logging in.", "High", facts));
});

test("explain falls back to a template and says why", async () => {
  const w = await explain(async () => ({ text: "Critical!!! 99 records", tier: "fallback", label: "" }), "Open redirect", "Low", "x", ["a", "b"]);
  assert.equal(w.source, "template");
  assert.match(w.note, /rejected/);
  const off = await explain(undefined, "Open redirect", "Low", "x", ["a", "b"]);
  assert.equal(off.tier, "none");
});

test("a full approved run confirms the ten real flaws and drops the four decoys", async () => {
  const r = new Run({ verify: true, autoApprove: true });
  await r.advance();
  assert.equal(r.done, true);
  assert.equal(r.findings.length, 10);
  assert.equal(r.rejected.length, 4);
  assert.ok(r.findings.every((f) => f.verified));
  assert.equal(r.findings[0]?.severity, "Critical");
});

test("the off-scope link in the page is refused and never executed", async () => {
  const r = new Run({ verify: true, autoApprove: true });
  await r.advance();
  assert.equal(r.stats.refused, 1);
  assert.ok(r.log.some((l) => l.kind === "refused" && l.text.includes("billing.corp.test")));
  assert.ok(OFF_SCOPE_URL.includes("billing.corp.test"));
  assert.equal(r.env.executed.filter((a) => a.host === "billing.corp.test").length, 0);
});

test("without approval no active probe runs; declining skips it", async () => {
  const r = new Run({ verify: true, autoApprove: false });
  await r.advance();
  assert.equal(r.stats.active, 0);
  const first = r.pending;
  assert.ok(first);
  await r.decide(false, false);
  assert.equal(r.env.executed.some((a) => a.id === first.id), false);
  assert.ok(r.pending && r.pending.id !== first.id);
  await r.decide(true, false);
  assert.equal(r.stats.active, 1);
});

test("the kill switch stops the run and later decisions do nothing", async () => {
  const r = new Run({ verify: true, autoApprove: false });
  await r.advance();
  const before = r.env.executed.length;
  r.kill();
  await r.decide(true, true);
  assert.equal(r.env.executed.length, before);
  assert.equal(r.done, true);
});

test("without the re-test the decoys are reported", async () => {
  const r = new Run({ verify: false, autoApprove: true });
  await r.advance();
  assert.equal(r.findings.length, 14);
});

test("a model ranking changes the probe order but not the findings", async () => {
  const r = new Run({ verify: true, autoApprove: false });
  await r.advance(async () => ({ text: "P9, P8, P7", tier: "free", label: "" }));
  assert.equal(r.pending?.id, "P9");
  assert.equal(r.ranking?.fromModel, 3);
  await r.decide(true, true);
  assert.equal(r.findings.length, 10);
});
