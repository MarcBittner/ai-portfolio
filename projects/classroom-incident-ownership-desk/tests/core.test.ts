import { generateLogs, perMinute } from "../lib/sim";
import { firstPage, burnRate } from "../lib/slo";
import { diagnose } from "../lib/diagnose";
import { SubmissionStore } from "../lib/store";
import { findUnused, deleteUnused, declarations } from "../lib/deadcode";
import { CORPUS } from "../lib/corpus";
import { aiPostmortem, templatePostmortem } from "../lib/postmortem";

const logs = generateLogs();
const stats = perMinute(logs);

describe("burn-rate paging", () => {
  it("does not page before the bad release", () => {
    expect(burnRate(stats, 39, 15)).toBeLessThan(1);
  });
  it("pages within five minutes of the deploy at minute 40", () => {
    const page = firstPage(stats);
    expect(page).not.toBeNull();
    expect(page!.firedAt).toBeGreaterThanOrEqual(40);
    expect(page!.firedAt).toBeLessThanOrEqual(45);
  });
});

describe("diagnosis", () => {
  const d = diagnose(logs);
  it("blames v142 and the rural district", () => {
    expect(d.culprit?.release).toBe("v142");
    expect(d.segment?.district).toBe("rural");
    expect(d.onsetMinute).toBe(40);
  });
  it("counts keys written twice", () => {
    expect(d.duplicateKeys).toBeGreaterThan(50);
  });
  it("finds nothing in a healthy window", () => {
    const healthy = diagnose(logs.filter((l) => l.t < 40));
    expect(healthy.culprit).toBeNull();
    expect(healthy.hypothesis).toMatch(/No incident/);
  });
});

describe("submission store", () => {
  it("v141 dedupes a retried key", () => {
    const s = new SubmissionStore();
    s.put("k", "a", "x", "v141");
    expect(s.put("k", "a", "x", "v141").deduped).toBe(true);
    expect(s.duplicates()).toBe(0);
  });
  it("v142 stores a retried key twice", () => {
    const s = new SubmissionStore();
    s.put("k", "a", "x", "v142");
    s.put("k", "a", "x", "v142");
    expect(s.duplicates()).toBe(1);
  });
});

describe("dead code sweep", () => {
  it("finds the unused symbols and spares the used ones", () => {
    const names = findUnused(CORPUS).map((u) => u.symbol).sort();
    expect(names).toEqual(["OLD_PAGE_SIZE", "debugDump", "legacyDueLabel", "retryWithBackoffV1"]);
  });
  it("deletes them and leaves nothing unused", () => {
    const { files, removed } = deleteUnused(CORPUS);
    expect(removed).toHaveLength(4);
    expect(findUnused(files)).toEqual([]);
    expect(files.find((f) => f.name === "assignments.ts")!.source).not.toMatch(/legacyDueLabel/);
    expect(files.find((f) => f.name === "sync.ts")!.source).toMatch(/pendingForSync/);
  });
  it("brace-matches a multi-line function", () => {
    const d = declarations("export function a() {\n  if (x) {\n    y();\n  }\n}\n\nexport const b = 1;\n");
    expect(d.map((x) => [x.name, x.start, x.end])).toEqual([["a", 0, 4], ["b", 6, 6]]);
  });
});

describe("postmortem", () => {
  const d = diagnose(logs);
  it("falls back to a labelled template with no gateway", async () => {
    delete process.env.LLM_GATEWAY_URL;
    const r = await aiPostmortem(d, "t");
    expect(r.source).toMatch(/^template/);
    expect(r.text).toBe(templatePostmortem(d));
  });
  it("labels a gateway answer by tier and rejects the offline tier", async () => {
    process.env.LLM_GATEWAY_URL = "http://gw";
    const ok = (tier: string) => (async () => new Response(JSON.stringify({ choices: [{ message: { content: "Summary: x" } }], x_tier: tier }))) as typeof fetch;
    expect((await aiPostmortem(d, "t", ok("free"))).source).toBe("model via gateway (free tier)");
    expect((await aiPostmortem(d, "t", ok("offline"))).source).toMatch(/^template/);
    delete process.env.LLM_GATEWAY_URL;
  });
});
