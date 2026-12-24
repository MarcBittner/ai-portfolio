import { describe, expect, it } from "vitest";
import { sampleWorkspace } from "./sample";
import { applyDraft, draftException, exceptionProof } from "./exception";
import { buildPlan } from "./plan";
import { type Workspace, addLogs, draftOrg, rehearse, suggestAttachment, validateOrg, validatePolicy } from "./rehearse";
import type { Policy } from "./iam";

const NOW = "2026-06-01T12:00:00Z";
const ws = (): Workspace => sampleWorkspace(NOW);
const id = (w: Workspace, name: string) => w.org.nodes.find((n) => n.name === name)!.id;
const acct = (w: Workspace, name: string) => rehearse(w).accounts.find((a) => a.account.name === name)!;
const verdicts = (w: Workspace) => Object.fromEntries(rehearse(w).accounts.filter((a) => a.moving).map((a) => [a.account.name, a.verdict]));

describe("the sample wave", () => {
  it("lets one account of six move as it stands", () => {
    expect(verdicts(ws())).toEqual({
      "permits-portal-prod": "stop", "case-records-prod": "stop", "identity-bridge-prod": "stop",
      "data-exchange-prod": "unknown", "survey-tools-test": "go", "analytics-lab": "stop",
    });
  });
  it("agrees with the log on every call that works today", () => {
    for (const a of rehearse(ws()).accounts) expect(a.mismatches, a.account.name).toEqual([]);
  });
  it("finds the us-east-1 certificate and firewall calls behind a content delivery network", () => {
    const a = acct(ws(), "permits-portal-prod");
    expect(a.breaks.map((b) => `${b.call.action} ${b.call.region}`).sort()).toEqual(["acm:DescribeCertificate us-east-1", "acm:RequestCertificate us-east-1", "wafv2:GetWebACL us-east-1", "wafv2:UpdateWebACL us-east-1"]);
    expect(new Set(a.breaks.flatMap((b) => b.after.causes.map((c) => c.sid)))).toEqual(new Set(["DenyOutsideHomeRegions"]));
  });
  it("finds a recovery step no log has seen", () => {
    const a = acct(ws(), "case-records-prod");
    expect(a.breaks.length).toBeGreaterThan(0);
    expect(a.breaks.every((b) => b.call.source === "recovery plan")).toBe(true);
  });
  it("reports a guardrail that the target OU does not have", () => {
    // Threat detection is not lost: the sandbox allow list does not name it, and what no level allows is denied.
    expect(acct(ws(), "analytics-lab").controls.filter((c) => c.state === "lost").map((c) => c.control.id)).toEqual(["public-storage"]);
  });
  it("changes the advice when the destination changes", () => {
    const w = ws();
    w.moves[id(w, "permits-portal-prod")] = id(w, "Security");
    expect(acct(w, "permits-portal-prod").breaks).toEqual([]);
    expect(acct(w, "permits-portal-prod").controls.some((c) => c.state === "lost")).toBe(true);
  });
});

describe("what the log cannot tell", () => {
  it("asks for the tag, and the answer decides", () => {
    const w = ws();
    const a = acct(w, "data-exchange-prod");
    const q = a.questions.find((x) => x.key === "aws:PrincipalTag/duty")!;
    expect(q.principal).toMatch(/role\/exchange-network$/);
    w.answers[q.id] = "something-else";
    expect(acct(w, "data-exchange-prod").verdict).toBe("stop");
    w.answers[q.id] = null;
    expect(acct(w, "data-exchange-prod").verdict).toBe("stop");
    w.answers[q.id] = "network-change";
    expect(acct(w, "data-exchange-prod").breaks).toEqual([]);
    expect(acct(w, "data-exchange-prod").questions).toEqual([]);
  });
  it("keeps a blind spot open until someone signs for it", () => {
    const w = ws();
    const a = acct(w, "data-exchange-prod");
    w.answers[a.questions[0].id] = "network-change";
    expect(acct(w, "data-exchange-prod").verdict).toBe("unknown");
    const spot = a.blindSpots[0];
    expect(spot).toMatchObject({ service: "s3", sid: "RequireModernTls" });
    const signed = { ...w, accepted: { [spot.id]: "Owner checked the client list" } };
    expect(acct(signed, "data-exchange-prod").verdict).toBe("go");
  });
  it("an old client in pasted data events turns the blind spot into a finding", () => {
    const w = ws();
    const account = id(w, "data-exchange-prod");
    const rec = (tlsVersion: string) => JSON.stringify({ Records: [{ eventVersion: "1.11", eventTime: NOW, eventSource: "s3.amazonaws.com", eventName: "PutObject", awsRegion: "us-east-2", recipientAccountId: account, eventCategory: "Data", managementEvent: false, tlsDetails: { tlsVersion }, requestParameters: { bucketName: "exchange-inbox", key: "a" }, userIdentity: { type: "IAMUser", accountId: account, arn: `arn:aws:iam::${account}:user/partner-drop`, userName: "partner-drop" } }] });
    const good = addLogs(w, rec("TLSv1.2"));
    expect(good.message).toMatch(/1 record/);
    // A few good records do not prove that every client is good, so a person still has to say so.
    expect(acct(good.workspace, "data-exchange-prod").blindSpots).toMatchObject([{ service: "s3", loaded: 1 }]);
    const old = acct(addLogs(w, rec("TLSv1.1")).workspace, "data-exchange-prod");
    expect(old.verdict).toBe("stop");
    expect(old.breaks[0].after.causes[0].sid).toBe("RequireModernTls");
  });
  it("refuses logs of accounts that are not in the organization", () => {
    const rec = JSON.stringify({ Records: [{ eventVersion: "1.11", eventTime: NOW, eventSource: "s3.amazonaws.com", eventName: "PutObject", awsRegion: "us-east-2", recipientAccountId: "999999999999", userIdentity: { type: "Root", accountId: "999999999999", arn: "arn:aws:iam::999999999999:root" } }] });
    expect(() => addLogs(ws(), rec)).toThrow(/999999999999/);
  });
  it("gives no go without a log", () => {
    const w = ws();
    w.calls = w.calls.filter((c) => c.account !== id(w, "survey-tools-test"));
    expect(acct(w, "survey-tools-test").verdict).toBe("unknown");
  });
  it("flags a log that contradicts the policies instead of trusting either", () => {
    const w = ws();
    const survey = id(w, "survey-tools-test");
    w.calls = w.calls.map((c) => (c.account === survey ? { ...c, region: "eu-west-1", keys: { ...c.keys, "aws:requestedregion": ["eu-west-1"] } } : c));
    expect(acct(w, "survey-tools-test").mismatches.length).toBeGreaterThan(0);
    expect(acct(w, "survey-tools-test").verdict).toBe("unknown");
  });
});

describe("exceptions", () => {
  const forPortal = (w: Workspace) => {
    const a = acct(w, "permits-portal-prod");
    return draftException(w, a.account.id, a.breaks, a.breaks[0].after.causes[0], "2026-08-30");
  };
  it("covers one role, those actions and that region, and ends by itself", () => {
    const w = ws();
    const ex = forPortal(w);
    const proof = exceptionProof(w, ex);
    expect(proof.map((p) => [p.id, p.ok])).toEqual([["fixes", true], ["others", true], ["regions", true], ["expires", true], ["controls", true], ["neighbours", true]]);
    w.exceptions.push(ex);
    expect(acct(w, "permits-portal-prod").verdict).toBe("go");
    w.date = "2026-08-31T00:00:01Z";
    expect(acct(w, "permits-portal-prod").verdict).toBe("stop");
  });
  it("rewrites the statement as worked out by hand", () => {
    const base: Policy = { id: "p", name: "p", doc: { Version: "2012-10-17", Statement: [{ Sid: "R", Effect: "Deny", NotAction: ["iam:*"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2"] } } }] } };
    const P = "arn:aws:iam::111111111111:role/d";
    const got = applyDraft(base, { id: "e", account: "111111111111", policyId: "p", nodeId: "n", kind: "deny", sid: "R", actions: ["acm:RequestCertificate"], principal: P, regions: ["us-east-1"], until: "2026-08-30", reason: "" });
    expect(got.doc.Statement).toEqual([
      { Sid: "R", Effect: "Deny", NotAction: ["iam:*", "acm:RequestCertificate"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2"] } } },
      { Sid: "REx1", Effect: "Deny", Action: ["acm:RequestCertificate"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2"] }, ArnNotLike: { "aws:PrincipalArn": [P] } } },
      { Sid: "REx1Ends", Effect: "Deny", Action: ["acm:RequestCertificate"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2"] }, ArnLike: { "aws:PrincipalArn": [P] }, DateGreaterThan: { "aws:CurrentTime": "2026-08-30T23:59:59Z" } } },
      { Sid: "REx1Region", Effect: "Deny", Action: ["acm:RequestCertificate"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2", "us-east-1"] } } },
    ]);
  });
  it("refuses an exception from a rule that allows none", () => {
    const w = ws();
    const a = acct(w, "identity-bridge-prod");
    expect(() => draftException(w, a.account.id, a.breaks, a.breaks[0].after.causes[0], "2026-08-30")).toThrow(/no exceptions/i);
  });
  it("shows the cost when a wildcard rule can only be lifted as a whole", () => {
    const w = ws();
    const dp = w.org.policies.find((p) => p.name === "approved-regions")!;
    dp.doc.Statement = [{ Sid: "DenyOutsideHomeRegions", Effect: "Deny", Action: ["acm:*", "wafv2:*", "ec2:*"], Resource: "*", Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2", "us-west-2"] }, StringLike: { "aws:RequestedRegion": "*" } } }];
    const proof = exceptionProof(w, forPortal(w));
    expect(proof.find((p) => p.id === "fixes")!.ok).toBe(true);
    expect(proof.find((p) => p.id === "wide")).toMatchObject({ ok: false });
  });
  it("two exceptions on the same rule keep their own end dates", () => {
    const w = ws();
    w.exceptions.push(forPortal(w));
    const b = acct(w, "case-records-prod");
    const second = { ...draftException(w, b.account.id, b.breaks, b.breaks[0].after.causes[0], "2026-07-01") };
    w.exceptions.push(second);
    expect(verdicts(w)).toMatchObject({ "permits-portal-prod": "go", "case-records-prod": "go" });
    w.date = "2026-07-15T00:00:00Z";
    expect(verdicts(w)).toMatchObject({ "permits-portal-prod": "go", "case-records-prod": "stop" });
  });
  it("adds to an allow list when the cause is a missing allow, not a deny", () => {
    const w = ws();
    const a = acct(w, "analytics-lab");
    const b = a.breaks[0];
    expect(b.after.causes[0].kind).toBe("no-allow");
    const ex = draftException(w, a.account.id, a.breaks, b.after.causes[0], "2026-08-30");
    expect(exceptionProof(w, ex).every((p) => p.ok)).toBe(true);
    w.exceptions.push(ex);
    expect(acct(w, "analytics-lab").breaks).toEqual([]);
  });
  it("leaves the policy when its account is held back", () => {
    const w = ws();
    w.exceptions.push(forPortal(w));
    w.held[id(w, "permits-portal-prod")] = "later";
    expect(draftOrg(w).org.policies).toEqual(w.org.policies);
  });
});

describe("recovery of a lost guardrail", () => {
  it("proposes a policy that restores it and breaks nothing", () => {
    const w = ws();
    const a = acct(w, "analytics-lab");
    const s = suggestAttachment(w, a.account.id, "public-storage")!;
    expect(s.policy.name).toBe("data-protection");
    expect(s.newlyBlocked).toBe(0);
    w.attachments.push({ nodeId: s.nodeId, policyId: s.policy.id });
    expect(acct(w, "analytics-lab").controls.filter((c) => c.state === "lost")).toEqual([]);
  });
});

describe("the change plan", () => {
  const ready = () => {
    const w = ws();
    const a = acct(w, "permits-portal-prod");
    w.exceptions.push(draftException(w, a.account.id, a.breaks, a.breaks[0].after.causes[0], "2026-08-30"));
    return w;
  };
  it("updates policies before the move that needs them and leaves out what is not ready", () => {
    const plan = buildPlan(ready());
    expect(plan.steps.map((s) => s.title)).toEqual(["Update approved-regions", "Move survey-tools-test to Non-production", "Move permits-portal-prod to Production"]);
    expect(plan.steps.every((s) => s.newlyBlocked === 0)).toBe(true);
    expect(plan.leftOut.map((l) => l.name)).toHaveLength(4);
    expect(plan.script.indexOf("update-policy")).toBeLessThan(plan.script.indexOf("move-account"));
    expect(plan.script).toMatch(/Undo/);
  });
  it("is refused while a policy edit would break an account that stays where it is", () => {
    const w = ready();
    const p = w.org.policies.find((x) => x.name === "data-protection")!;
    w.edits[p.id] = { ...p.doc, Statement: [...p.doc.Statement, { Sid: "NoObjects", Effect: "Deny", Action: "s3:PutObject", Resource: "*" }] };
    const plan = buildPlan(w);
    expect(plan.refused.join(" ")).toMatch(/grants-intake-prod/);
    expect(plan.script).toBe("");
  });
  it("keeps names and reasons out of the shell", () => {
    const w = ready();
    w.org.policies.find((p) => p.name === "approved-regions")!.name = "x'; reboot #";
    w.exceptions[0].reason = "late\nreboot";
    const lines = buildPlan(w).script.split("\n");
    expect(lines.filter((l) => l.includes("reboot") && !l.startsWith("#")).every((l) => l.includes("'x-reboot-") || l.includes("'file://x-reboot-"))).toBe(true);
    expect(lines).not.toContain("reboot");
  });
  it("does not deploy an exception for an account that is left out", () => {
    const w = ready();
    w.held[id(w, "permits-portal-prod")] = "later";
    expect(buildPlan(w).steps.map((s) => s.title)).toEqual(["Move survey-tools-test to Non-production"]);
  });
});

describe("input checks", () => {
  const doc = (s: object) => JSON.stringify({ Version: "2012-10-17", Statement: [s] });
  it.each([
    ["{", /JSON/], [doc({ Effect: "Maybe", Action: "*", Resource: "*" }), /Effect/], [doc({ Effect: "Deny", Resource: "*" }), /Action/],
    [doc({ Effect: "Deny", Action: "*" }), /Resource/], [doc({ Effect: "Deny", Action: "*", Resource: "*", Principal: "*" }), /Principal/],
    [doc({ Sid: "has space", Effect: "Deny", Action: "*", Resource: "*" }), /Sid/],
    [doc({ Effect: "Deny", Action: Array.from({ length: 900 }, (_, i) => `ec2:Action${i}`), Resource: "*" }), /10,240/],
    [doc({ Effect: "Deny", Action: "*", Resource: "*", Condition: { StringEquals: "x" } }), /Condition/],
  ])("rejects a bad policy %#", (t, want) => expect(() => validatePolicy(t)).toThrow(want));
  it("rejects an organization that is not a tree", () => {
    const w = ws();
    expect(() => validateOrg(JSON.stringify(w.org))).not.toThrow();
    const loop = structuredClone(w.org); loop.nodes.find((n) => n.name === "Workloads")!.parent = id(w, "Production");
    expect(() => validateOrg(JSON.stringify(loop))).toThrow(/loop/);
    const none = structuredClone(w.org); none.nodes.find((n) => n.name === "Sandbox")!.policies = [];
    expect(() => validateOrg(JSON.stringify(none))).toThrow(/Sandbox/);
    const lost = structuredClone(w.org); lost.nodes[2].policies.push("p-nope");
    expect(() => validateOrg(JSON.stringify(lost))).toThrow(/p-nope/);
    expect(() => validateOrg('{"nodes":5}')).toThrow();
  });
});
