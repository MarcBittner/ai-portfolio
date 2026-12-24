import { describe, expect, it } from "vitest";
import { draftException, exceptionProof } from "./exception";
import { glob } from "./iam";
import { addLogs, readDay, rehearse, validateOrg } from "./rehearse";
import { sampleWorkspace } from "./sample";
import { parseTrail } from "./trail";

const NOW = "2026-06-01T12:00:00Z";
const ws = () => sampleWorkspace(NOW);
const edited = (change: (o: any) => void) => { const o = structuredClone(ws().org) as any; change(o); return () => validateOrg(JSON.stringify(o)); };
const record = (over: object = {}) => ({ eventVersion: "1.11", eventID: "e-1", eventTime: NOW, eventSource: "s3.amazonaws.com", eventName: "PutObject", awsRegion: "us-east-2", recipientAccountId: "210450000459", eventCategory: "Data", tlsDetails: { tlsVersion: "TLSv1.1" }, requestParameters: { bucketName: "exchange-inbox", key: "a" }, userIdentity: { type: "IAMUser", accountId: "210450000459", arn: "arn:aws:iam::210450000459:user/partner-drop", userName: "partner-drop" }, ...over });

describe("an organization file that is not as expected", () => {
  it("does not follow a parent of the root, which would never end", () => {
    const org = edited((o) => { o.nodes[0].parent = o.nodes[1].id; })();
    expect(org.nodes[0].parent).toBeNull();
  });
  it.each([
    ["a policy id used twice", (o: any) => o.policies.push(o.policies[1]), /used twice/],
    ["a recovery plan that is not a list", (o: any) => { o.nodes[9].recoveryPlan = 7; }, /recoveryPlan/],
    ["a description that is not text", (o: any) => { o.nodes[9].about = { a: 1 }; }, /about/],
    ["log days that are not a number", (o: any) => { o.nodes[9].logDays = {}; }, /logDays/],
    ["data events in another form", (o: any) => { o.nodes[9].dataEvents = { s3: { a: 1 } }; }, /dataEvents/],
    ["a guardrail id used twice", (o: any) => o.controls.push(o.controls[0]), /used twice/],
  ])("explains %s", (_n, change, want) => expect(edited(change)).toThrow(want));
});

describe("records", () => {
  it("counts a record once, however often it is loaded", () => {
    const one = addLogs(ws(), JSON.stringify([record(), record()]));
    expect(one.message).toMatch(/^1 record added.*1 left out: already loaded/);
    expect(() => addLogs(one.workspace, JSON.stringify([record()]))).toThrow(/already loaded/);
    const more = addLogs(one.workspace, JSON.stringify([record({ eventID: "e-2" })])).workspace;
    expect(more.calls.find((c) => c.principal.endsWith("partner-drop"))!.count).toBe(2);
    expect(more.org.nodes.find((n) => n.name === "data-exchange-prod")!.dataEvents).toEqual({ s3: 2 });
  });
  it("survives fields of the wrong kind", () => {
    const bad = [record({ userIdentity: { type: "IAMUser", arn: 5, accountId: 7 } }), record({ eventID: "e-3", userIdentity: { type: { a: 1 } } }), record({ eventID: "e-4", eventTime: "yesterday" }), record({ eventID: 4, errorCode: 5, sourceIPAddress: {}, resources: "x", tlsDetails: 3, requestParameters: "y" })];
    const got = parseTrail(JSON.stringify(bad));
    expect(got.calls.every((c) => typeof c.principal === "string")).toBe(true);
    expect(got.skipped["not a CloudTrail record"]).toBe(1);
  });
});

describe("matching stays quick", () => {
  it("on a pattern made of many stars", () => {
    const t = performance.now();
    expect(glob("*a".repeat(40) + "b", "a".repeat(200))).toBe(false);
    expect(glob("a*b?d*", "axxbbcd")).toBe(true);
    expect(glob("*.*", "a.b")).toBe(true);
    expect(glob("", "")).toBe(true);
    expect(glob("a?", "a")).toBe(false);
    expect(performance.now() - t).toBeLessThan(200);
  });
});

describe("dates", () => {
  it.each([["2026-06-01", true], ["", false], ["275760-09-14", false], ["0002-01-01", false], ["2026-13-01", false]])("%s", (d, ok) => expect(readDay(d) !== null).toBe(ok));
});

describe("a failed check says what failed", () => {
  it("when the end date has passed", () => {
    const w = ws();
    const a = rehearse(w).accounts.find((x) => x.account.name === "permits-portal-prod")!;
    const p = exceptionProof(w, draftException(w, a.account.id, a.breaks, a.breaks[0].after.causes[0], "2026-05-01"));
    const ends = p.find((x) => x.id === "expires")!;
    expect(ends.ok).toBe(false);
    expect(ends.text).toMatch(/not after/);
    // The exception is over, so other roles and regions are still blocked and those checks hold.
    expect(p.find((x) => x.id === "others")!.ok).toBe(true);
  });
  it("tries a region the exception does not name", () => {
    const w = ws();
    w.calls = w.calls.map((c) => (c.action === "acm:RequestCertificate" ? { ...c, region: "eu-west-1", keys: { ...c.keys, "aws:requestedregion": ["eu-west-1"] } } : c));
    const legacy = w.org.policies.find((p) => p.name === "legacy-rules")!;
    legacy.doc.Statement = legacy.doc.Statement.slice(1);
    const a = rehearse(w).accounts.find((x) => x.account.name === "permits-portal-prod")!;
    const region = exceptionProof(w, draftException(w, a.account.id, a.breaks, a.breaks[0].after.causes[0], "2026-08-30")).find((x) => x.id === "regions")!;
    expect(region.ok).toBe(true);
    expect(region.text).not.toMatch(/Tried in eu-west-1/);
  });
});
