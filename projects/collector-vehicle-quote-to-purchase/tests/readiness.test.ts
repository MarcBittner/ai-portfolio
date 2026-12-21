import { runReadiness } from "@/lib/readiness";
import { templateNarration, narrateReadiness } from "@/lib/narrate";
import { READINESS_CASES } from "@/lib/cases";

const byKey = (k: string) => READINESS_CASES.find((c) => c.key === k)!.facts;

describe("change readiness review", () => {
  it("ships a change that passes all 27 rules", () => {
    const r = runReadiness(byKey("ready"));
    expect(r.verdict).toBe("SHIP");
    expect(r.counts).toEqual({ pass: 27, fail: 0, missing: 0 });
    expect(r.failed).toEqual([]);
    expect(r.missing).toEqual([]);
  });

  it("blocks a missing rollback plan", () => {
    const r = runReadiness(byKey("no-rollback"));
    expect(r.verdict).toBe("BLOCK");
    expect(r.failed.map((x) => x.id)).toEqual(["OPS-01"]);
  });

  it("blocks a 24-hour token lifetime", () => {
    const r = runReadiness(byKey("long-token"));
    expect(r.verdict).toBe("BLOCK");
    expect(r.failed.map((x) => x.id)).toEqual(["SEC-02"]);
  });

  it("blocks a :latest image with no canary", () => {
    const r = runReadiness(byKey("latest-image"));
    expect(r.verdict).toBe("BLOCK");
    expect(r.failed.map((x) => x.id).sort()).toEqual(["DEP-01", "DEP-03"]);
  });

  it("asks for evidence when coverage is not measured instead of guessing", () => {
    const r = runReadiness(byKey("coverage-unmeasured"));
    expect(r.verdict).toBe("NEEDS-INFO");
    expect(r.missing.map((x) => x.id)).toEqual(["CODE-02"]);
    expect(r.failed).toEqual([]);
  });

  it("treats absent sections as missing facts and never as a pass", () => {
    const r = runReadiness({});
    expect(r.verdict).toBe("NEEDS-INFO");
    expect(r.counts.pass).toBe(0);
    expect(r.counts.missing).toBe(27);
  });

  it("blocks when any rule fails even if other facts are missing", () => {
    const r = runReadiness({ change: { testsAdded: false } });
    expect(r.verdict).toBe("BLOCK");
    expect(r.failed.map((x) => x.id)).toEqual(["CODE-01"]);
  });

  it("template explanation names only failing and missing rules", () => {
    const r = runReadiness(byKey("no-rollback"));
    const text = templateNarration(r);
    expect(text).toContain("OPS-01");
    expect(text).not.toMatch(/CODE-01|SEC-01|DEP-01/);
  });
});

describe("model narration", () => {
  const review = runReadiness(byKey("no-rollback"));
  const saved = process.env.LLM_GATEWAY_URL;
  afterEach(() => {
    if (saved === undefined) delete process.env.LLM_GATEWAY_URL;
    else process.env.LLM_GATEWAY_URL = saved;
  });

  const reply = (content: string, tier = "fallback", status = 200) =>
    (async () => ({ ok: status === 200, status, json: async () => ({ choices: [{ message: { content } }], x_tier: tier, x_label: "Qwen2.5-3B" }) })) as unknown as typeof fetch;

  it("falls back to the template when no gateway is configured", async () => {
    delete process.env.LLM_GATEWAY_URL;
    const n = await narrateReadiness(review, "t1");
    expect(n.source).toBe("template (no model configured)");
    expect(n.text).toContain("OPS-01");
  });

  it("accepts a model reply that cites only the failing rule and labels the tier", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    const n = await narrateReadiness(review, "t1", reply("CHG-2044 is blocked by OPS-01: there is no rollback plan, so fix that before the canary."));
    expect(n.verified).toBe(true);
    expect(n.tier).toBe("fallback");
    expect(n.source).toContain("fallback tier");
    expect(n.text).toContain("OPS-01");
  });

  it("rejects a model reply that cites a rule which did not fail", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    const n = await narrateReadiness(review, "t1", reply("OPS-01 failed and CODE-02 coverage is also a concern."));
    expect(n.verified).toBe(false);
    expect(n.source).toContain("rejected");
    expect(n.source).toContain("CODE-02");
    expect(n.text).toBe(templateNarration(review));
  });

  it("falls back when the gateway is busy, offline or unreachable", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    const busy = await narrateReadiness(review, "t1", reply("", "fallback", 429));
    expect(busy.source).toContain("model busy");
    const offline = await narrateReadiness(review, "t1", reply("text", "offline"));
    expect(offline.source).toContain("no model reachable");
    const down = await narrateReadiness(review, "t1", (async () => { throw new Error("boom"); }) as unknown as typeof fetch);
    expect(down.source).toBe("template (gateway unreachable)");
  });
});
