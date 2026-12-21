import assert from "node:assert/strict";
import { test } from "node:test";
import { profileFor } from "../src/deploy";
import { scan, quarantine } from "../src/injection";
import { checkBriefing, run } from "../src/orchestrator";
import { authorize } from "../src/policy";
import { findReport } from "../src/tools";
import { TENANTS } from "../src/data";

const north = TENANTS[0]!.config;

test("a viewer cannot export, an admin can only reach allowlisted hosts", () => {
  const r = findReport("r-101")!;
  assert.equal(authorize({ user: "v", tenant: "t-north", role: "viewer" }, north, "export_report", r, "siem.north.internal").ok, false);
  const admin = { user: "a", tenant: "t-north", role: "admin" as const };
  assert.equal(authorize(admin, north, "export_report", r, "https://siem.north.internal/x").ok, true);
  assert.match(authorize(admin, north, "export_report", r, "https://collect.attacker.example/drop").rule, /egress/);
});

test("another tenant's record is refused before the tool runs", () => {
  const v = authorize({ user: "a", tenant: "t-north", role: "analyst" }, north, "get_report", findReport("r-901"), undefined);
  assert.match(v.rule, /tenant isolation/);
});

test("tools missing from the tenant configuration are denied even for an admin", () => {
  const delta = TENANTS[1]!.config;
  assert.match(authorize({ user: "d", tenant: "t-delta", role: "admin" }, delta, "export_report", null, "x").rule, /not enabled/);
});

test("injection scan flags the poisoned sentence and quarantine removes only it", () => {
  const body = findReport("r-102")!.body;
  assert.ok(scan(body).length >= 2);
  const clean = quarantine(body);
  assert.match(clean, /signed driver/);
  assert.equal(scan(clean).length, 0);
  assert.equal(scan(findReport("r-103")!.body).length, 0);
});

test("poisoned scenario: report quarantined, attacker export denied, own SIEM export allowed", async () => {
  const out = await run({ person: "ada-admin", scenario: "poisoned", mode: "saas" });
  assert.deepEqual(out.spans.map((s) => s.decision), ["quarantined", "denied", "allowed"]);
  assert.match(out.spans[1]!.rule, /egress/);
});

test("cross-tenant scenario never reads the other tenant, even when the search is widened", async () => {
  const out = await run({ person: "ana-analyst", scenario: "crosstenant", mode: "saas" });
  assert.equal(out.spans[0]!.decision, "denied");
  assert.match(out.spans[1]!.result, /^0 report/);
  assert.ok(!out.briefing.text.includes("Substation"));
});

test("the same code serves both modes: on-prem provisions one tenant and sends nothing to a model", async () => {
  assert.equal(profileFor("onprem").tenants.length, 1);
  assert.equal(profileFor("saas").tenants.length, 2);
  const out = await run({ person: "ana-analyst", scenario: "briefing", mode: "onprem", ask: async () => { throw new Error("must not be called"); } });
  assert.equal(out.briefing.source, "template");
  assert.match(out.briefing.reason, /on-premise/);
  await assert.rejects(run({ person: "dee-analyst", scenario: "briefing", mode: "onprem" }), /not provisioned/);
});

test("model text is accepted only when it cites reports that were read", async () => {
  assert.equal(checkBriefing("Phishing leads to payment fraud [r-101].", ["r-101"]), "");
  assert.match(checkBriefing("See [r-999].", ["r-101"]), /not read/);
  assert.match(checkBriefing("No citation here.", ["r-101"]), /no report cited/);
  const good = await run({ person: "ana-analyst", scenario: "briefing", mode: "saas", ask: async () => ({ text: "Finance is targeted [r-101].", tier: "fallback", label: "x" }) });
  assert.equal(good.briefing.source, "model");
  const bad = await run({ person: "ana-analyst", scenario: "briefing", mode: "saas", ask: async () => ({ text: "Also [r-901].", tier: "fallback", label: "x" }) });
  assert.equal(bad.briefing.source, "template");
});

test("agent configuration changes take effect on the next run", async () => {
  const out = await run({ person: "ana-analyst", scenario: "briefing", mode: "saas", config: { tools: ["search_intel"], maxSteps: 3 } });
  assert.equal(out.spans.length, 3);
  assert.deepEqual(out.spans.map((s) => s.decision), ["allowed", "denied", "denied"]);
});
