import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { parseRules, proposeWithModel, verifyProposal } from "@/lib/intent";
import { confidence } from "@/lib/facts";
import { matchCompany, parseCsv } from "@/lib/crm";
import { COMPANIES, SOURCES } from "@/lib/universe";

describe("rules parser", () => {
  test("sector, stage, city and hiring", () => {
    expect(parseRules("fintech companies that have raised a seed round in New York that are hiring").map((c) => `${c.field}=${c.value}`))
      .toEqual(["sector=fintech", "stage=seed", "hq=New York", "hiring=yes"]);
    expect(parseRules("climate companies that have raised a series B").map((c) => c.value)).toEqual(["climate", "series_b"]);
    expect(parseRules("hello")).toEqual([]);
  });
});

describe("model proposal is verified by code", () => {
  test("only criteria the sources can verify are kept", () => {
    const v = verifyProposal([
      { field: "sector", value: "cybersecurity" },
      { field: "stage", value: "series_z" },
      { field: "revenue", value: "10M" },
      { field: "hq", value: "Atlantis" },
      { field: "sector", value: "fintech" },
      "junk",
    ]);
    expect(v.accepted.map((c) => c.value)).toEqual(["cybersecurity"]);
    expect(v.rejected).toHaveLength(5);
    expect(verifyProposal("not a list").accepted).toEqual([]);
  });

  test("no gateway, a bad status and a throwing gateway never block the rules engine", async () => {
    expect((await proposeWithModel("q", fetch, undefined)).ok).toBe(false);
    const bad = (async () => new Response("{}", { status: 503 })) as unknown as typeof fetch;
    expect((await proposeWithModel("q", bad, "http://gw")).ok).toBe(false);
    const boom = (async () => { throw new Error("down"); }) as unknown as typeof fetch;
    expect((await proposeWithModel("q", boom, "http://gw")).ok).toBe(false);
  });

  test("a gateway answer is parsed and filtered", async () => {
    const content = 'Sure: {"criteria":[{"field":"sector","value":"fintech"},{"field":"stage","value":"nonsense"}]}';
    const ok = (async () => Response.json({ choices: [{ message: { content } }] })) as unknown as typeof fetch;
    const r = await proposeWithModel("q", ok, "http://gw");
    expect(r.ok).toBe(true);
    expect(r.verified!.accepted.map((c) => c.value)).toEqual(["fintech"]);
    expect(r.verified!.rejected).toHaveLength(1);
  });
});

describe("helpers", () => {
  test("csv with quoted commas", () => {
    expect(parseCsv('name,hq\n"Acme, Inc.","Boston, MA"')).toEqual([["name", "hq"], ["Acme, Inc.", "Boston, MA"]]);
  });
  test("name matching: exact, suffix, partial, none", () => {
    expect(matchCompany("Ironvale Security Inc.")!.score).toBe(1);
    expect(matchCompany("Portcall Logistics")!.score).toBe(0.75);
    expect(matchCompany("Zephyrine Robotics")).toBeNull();
  });
  test("confidence drops for stale sources and rises with corroboration", () => {
    expect(confidence("website", "2026-11-01")).toBe(0.92);
    expect(confidence("website", "2022-01-01")).toBeLessThan(0.7);
    expect(confidence("report", "2026-10-01", true)).toBe(0.93);
  });
  test("every report has content and every company has a website and a job", () => {
    for (const s of SOURCES.filter((x) => x.kind === "report")) expect(s.paras.length).toBeGreaterThan(0);
    for (const c of COMPANIES) {
      expect(SOURCES.some((s) => s.kind === "website" && s.company === c.id)).toBe(true);
      expect(SOURCES.some((s) => s.kind === "job" && s.company === c.id)).toBe(true);
    }
    expect(COMPANIES.filter((c) => c.decoy)).toHaveLength(3);
  });
});

describe("demo hygiene", () => {
  const files: string[] = [];
  const walk = (d: string) => {
    for (const f of readdirSync(d)) {
      const p = join(d, f);
      if (statSync(p).isDirectory()) walk(p);
      else if (/\.(tsx?|css)$/.test(f)) files.push(p);
    }
  };
  walk(join(__dirname, "..", "app"));
  const text = files.map((f) => readFileSync(f, "utf8")).join("\n");
  test("front-end source carries the D9 line and the synthetic label, and none of the banned strings", () => {
    expect(text).toContain("Independent portfolio demo built for Capix; not affiliated with Capix and not their product.");
    expect(text.toLowerCase()).toContain("synthetic");
    for (const bad of ["fallback", "qwen", "small model", "localhost", "127.0.0.1", "unsplash", "http://", "https://"]) expect(text.toLowerCase()).not.toContain(bad);
  });
});
