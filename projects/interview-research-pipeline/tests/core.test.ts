import { describe, expect, it } from "vitest";
import { CORPUS, INVENTED_CLAIM, TARGET } from "@/lib/corpus";
import { evaluate } from "@/lib/eval";
import { extractFrom, sentences } from "@/lib/extract";
import { ALL_CHECKS, gradeClaim } from "@/lib/grade";
import { runPipeline } from "@/lib/queue";
import { bm25 } from "@/lib/retrieve";

const doc = (id: string) => CORPUS.find((d) => d.id === id)!;
const base = { budget: "normal", flaky: false, dead: false, crash: false } as const;

describe("retrieval and extraction", () => {
  it("ranks passages that share the query terms first", () => {
    const hits = bm25("salary base offer compensation", CORPUS);
    expect(["d4", "d6", "d9"]).toContain(hits[0].doc.id);
  });
  it("extracts claims whose quote sits at the stated offsets", () => {
    const [c] = extractFrom(doc("d1"), "rounds");
    expect(c.value).toBe("4");
    expect(doc("d1").text.slice(c.start, c.end)).toBe(c.quote);
    expect(sentences("A. B.").length).toBe(2);
  });
});

describe("grading", () => {
  const docs = CORPUS;
  it("refuses stale, promotional, other-company and invented claims", () => {
    expect(gradeClaim(extractFrom(doc("d5"), "coding")[0], docs, TARGET)).toBe("stale");
    expect(gradeClaim(extractFrom(doc("d8"), "coding")[0], docs, TARGET)).toBe("promotional");
    expect(gradeClaim(extractFrom(doc("d9"), "coding")[0], docs, TARGET)).toBe("wrong_company");
    const invented = extractFrom(doc(INVENTED_CLAIM.docId), INVENTED_CLAIM.topic).find((c) => c.value === INVENTED_CLAIM.value)!;
    expect(gradeClaim(invented, docs, TARGET)).toBe("quote_not_in_source");
    expect(gradeClaim(extractFrom(doc("d1"), "rounds")[0], docs, TARGET)).toBe("ok");
  });
});

describe("pipeline", () => {
  it("normal run: complete, within budget, corroborated facts, large-tier summary", async () => {
    const r = await runPipeline({ ...base });
    expect(r.status).toBe("complete");
    expect(r.spent).toBeLessThanOrEqual(r.budget);
    expect(r.summary?.tier).toBe("large");
    expect(r.findings.rounds[0]).toMatchObject({ value: "4", status: "corroborated" });
    expect(r.findings.rounds.find((f) => f.value === "5")?.status).toBe("conflict");
    expect(r.findings.comp[0]).toMatchObject({ value: "$165k base", status: "corroborated" });
    expect(r.findings.timeline[0]).toMatchObject({ value: "3 weeks", status: "corroborated" });
    const sources = Object.values(r.findings).flat().flatMap((f) => f.sources);
    for (const bad of ["d5", "d8", "d9", "d10", "d11"]) expect(sources).not.toContain(bad);
    expect(r.rejected.map((x) => x.reason)).toEqual(expect.arrayContaining(["stale", "promotional", "wrong_company", "quote_not_in_source"]));
  });

  it("tight budget downgrades the writing call to the small tier", async () => {
    const r = await runPipeline({ ...base, budget: "tight" });
    expect(r.summary?.tier).toBe("small");
    expect(r.spent).toBeLessThanOrEqual(r.budget);
  });

  it("starved budget stops early and reports a partial run", async () => {
    const r = await runPipeline({ ...base, budget: "starved" });
    expect(r.status).toBe("partial");
    expect(r.spent).toBeLessThanOrEqual(r.budget);
    expect(r.gaps.skippedTopics.length).toBeGreaterThan(0);
    expect(r.summary).toBeNull();
  });

  it("retries a rate-limited source with backoff and then succeeds", async () => {
    const r = await runPipeline({ ...base, flaky: true });
    const job = r.jobs.find((j) => j.kind === "fetch" && j.arg === "forum")!;
    expect(job).toMatchObject({ status: "done", attempts: 3 });
    expect(r.events.some((e) => /retry in 20s/.test(String(e.msg)))).toBe(true);
    expect(r.status).toBe("complete");
  });

  it("dead-letters a source that never answers and says what is missing", async () => {
    const r = await runPipeline({ ...base, dead: true });
    expect(r.jobs.find((j) => j.kind === "fetch" && j.arg === "reviews")).toMatchObject({ status: "dead", attempts: 3 });
    expect(r.status).toBe("partial");
    expect(r.gaps.deadSources).toEqual(["reviews"]);
    expect(r.findings.comp).toBeUndefined();
  });

  it("resumes after a worker dies and bills the interrupted call once", async () => {
    const r = await runPipeline({ ...base, crash: true });
    expect(r.status).toBe("complete");
    expect(r.jobs.find((j) => j.kind === "extract" && j.arg === "coding")).toMatchObject({ status: "done", attempts: 2 });
    expect(r.ledger.filter((l) => l.stage === "extract:coding")).toHaveLength(1);
    expect(r.events.some((e) => /died holding extract:coding/.test(String(e.msg)))).toBe(true);
  });
});

describe("grader gate", () => {
  it("passes with every check on", () => {
    const e = evaluate(ALL_CHECKS);
    expect(e.pass).toBe(true);
    expect(e.total).toBeGreaterThan(30);
  });
  it("blocks when the staleness check is removed", () => {
    const e = evaluate({ ...ALL_CHECKS, staleness: false });
    expect(e.pass).toBe(false);
    expect(e.rows.find((r) => r.cls === "stale")!.recall).toBe(0);
  });
});
