import { describe, expect, it } from "vitest";
import { EvidenceLog } from "../src/evidence";
import { route } from "../src/main";
import { review } from "../src/rules";
import { SAMPLES } from "../src/samples";
import { BadChange } from "../src/types";

const rules = (k: string) => review(SAMPLES[k]).findings.map((f) => f.rule);

describe("rules", () => {
  it("blocks the unaudited export with an unscoped query and PHI in logs", () => {
    expect(review(SAMPLES.export).verdict).toBe("block");
    expect(rules("export")).toEqual(expect.arrayContaining(["unaudited-phi-access", "no-access-check", "phi-in-logs", "no-test-for-change"]));
  });
  it("blocks a change that weakens its own pipeline and a claim its run contradicts", () => {
    expect(rules("ci")).toEqual(expect.arrayContaining(["check-removed", "check-made-optional", "skipped-test", "claim-not-true", "eval-regression"]));
  });
  it("flags only the eval that regressed, not one inside the floor", () => {
    const f = review(SAMPLES.ci).findings.filter((x) => x.rule === "eval-regression");
    expect(f).toHaveLength(1);
    expect(f[0].message).toContain("crisis-escalation-routing");
  });
  it("blocks PHI sent to an outside model, a wide agent scope and real-looking fixtures", () => {
    expect(rules("llm")).toEqual(expect.arrayContaining(["phi-to-third-party", "agent-scope-too-wide", "real-looking-phi-in-fixture"]));
  });
  it("passes the scoped, audited, tested change and still asks for a human", () => {
    const v = review(SAMPLES.reminder);
    expect(v.findings).toEqual([]);
    expect(v.verdict).toBe("pass");
    expect(v.humanReview).toBe(true);
  });
  it("accepts a call to a covered internal gateway", () => {
    const c = structuredClone(SAMPLES.llm);
    c.diff = c.diff.replace("https://api.openai.com/v1/chat/completions", "http://llm-gateway.internal/v1/chat");
    expect(review(c).findings.map((f) => f.rule)).not.toContain("phi-to-third-party");
  });
  it("rejects input that is not a diff", () => {
    expect(() => review({ ...SAMPLES.reminder, diff: "hello" })).toThrow(BadChange);
  });
});

describe("evidence", () => {
  it("detects an edited entry", () => {
    const log = new EvidenceLog();
    const v = review(SAMPLES.export);
    log.append("a", v, "x");
    log.append("b", v, "y");
    expect(log.verify().ok).toBe(true);
    log.entries[0].decision = "merged";
    expect(log.verify()).toEqual({ ok: false, brokenAt: 1 });
  });
});

describe("api", () => {
  const post = (path: string, b: unknown) => route("POST", path, async () => b);
  it("refuses to approve a blocked change and approves a passing one", async () => {
    const blocked = (await post("/api/review", SAMPLES.export))[1] as { evidence: { seq: number } };
    expect((await post("/api/approve", { seq: blocked.evidence.seq, reviewer: "Dr Lee" }))[0]).toBe(409);
    const ok = (await post("/api/review", SAMPLES.reminder))[1] as { evidence: { seq: number } };
    expect((await post("/api/approve", { seq: ok.evidence.seq, reviewer: "Dr Lee" }))[0]).toBe(200);
    const ev = (await route("GET", "/api/evidence", async () => null))[1] as { chain: { ok: boolean } };
    expect(ev.chain.ok).toBe(true);
  });
  it("serves health", async () => {
    expect((await route("GET", "/health", async () => null))[0]).toBe(200);
  });
});
