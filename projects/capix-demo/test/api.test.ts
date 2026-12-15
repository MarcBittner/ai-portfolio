import { GET as audit } from "@/app/api/audit/route";
import { GET as bundle } from "@/app/api/bundle/route";
import { GET as company } from "@/app/api/company/[id]/route";
import { GET as crm, POST as crmPost } from "@/app/api/crm/route";
import { GET as queue } from "@/app/api/queue/route";
import { POST as review } from "@/app/api/review/route";
import { GET as search } from "@/app/api/search/route";
import { GET as source } from "@/app/api/source/[id]/route";
import { GET as health } from "@/app/health/route";
import { store } from "@/lib/state";

let n = 0;
const fresh = () => `s${++n}x${Date.now()}`;
const mk = (path: string, session: string, tenant = "fund-a", body?: unknown) =>
  new Request(`http://t${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-session": session, "x-tenant": tenant, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
const j = async (r: Response | Promise<Response>) => {
  const res = await r;
  return { status: res.status, body: await res.json() };
};
const ids = (id: string) => ({ params: Promise.resolve({ id }) });
const Q = "cybersecurity companies that have raised a series A";
const run = (q: string, s = fresh()) => j(search(mk(`/api/search?q=${encodeURIComponent(q)}`, s)));

describe("universe", () => {
  test("health and bundle counts", async () => {
    expect((await j(health())).body.status).toBe("ok");
    const b = (await j(bundle())).body;
    expect(b.counts).toEqual({ companies: 40, websites: 40, reports: 8, jobs: 60 });
    expect(new Set(b.companies.map((c: any) => c.sector)).size).toBe(6);
    expect(b.sample_csv.split("\n")).toHaveLength(21);
  });

  test("a source page opens with its date; unknown source is 404", async () => {
    const ok = await j(source(mk("/x", fresh()), ids("r-1")));
    expect(ok.body.synthetic).toBe(true);
    expect(ok.body.paras.length).toBeGreaterThan(0);
    expect((await j(source(mk("/x", fresh()), ids("zzz")))).status).toBe(404);
  });
});

describe("intent search", () => {
  test("returns at least 5 ranked results, each with sources", async () => {
    const r = (await run(Q)).body;
    expect(r.parser.tier).toBe("Rules engine (no model)");
    expect(r.parser.criteria.map((c: any) => c.field)).toEqual(["sector", "stage"]);
    const supported = r.results.filter((x: any) => x.chips.every((c: any) => c.status === "supported"));
    expect(supported.length).toBeGreaterThanOrEqual(5);
    for (const x of supported) {
      for (const c of x.chips) {
        expect(c.evidence.source).toMatch(/^[wrj]-/);
        expect(c.evidence.date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
        expect(c.evidence.snippet.length).toBeGreaterThan(10);
      }
    }
    expect(r.results.map((x: any) => x.rank)).toEqual(r.results.map((_: any, i: number) => i + 1));
    expect(r.excluded).toBeGreaterThan(20);
  });

  test("a criterion no source supports shows not found and ranks below supported matches", async () => {
    const r = (await run(Q)).body;
    const vantic = r.results.find((x: any) => x.name === "Vantic Zero");
    expect(vantic.chips.find((c: any) => c.field === "stage")).toMatchObject({ status: "not_found", value: null, evidence: null });
    const lastSupported = Math.max(...r.results.filter((x: any) => x.chips.every((c: any) => c.status === "supported")).map((x: any) => x.rank));
    expect(vantic.rank).toBeGreaterThan(lastSupported);
  });

  test("an unknown headquarters is not guessed", async () => {
    const r = (await run(`${Q} in New York`)).body;
    const marrow = r.results.find((x: any) => x.name === "Marrow Labs");
    expect(marrow.chips.find((c: any) => c.field === "hq").status).toBe("not_found");
    const full = r.results.filter((x: any) => x.chips.every((c: any) => c.status === "supported"));
    expect(full.map((x: any) => x.name)).toContain("Halcyon Cyber");
    expect(marrow.rank).toBeGreaterThan(Math.max(...full.map((x: any) => x.rank)));
    expect(r.results.find((x: any) => x.name === "Quillgate")).toBeUndefined();
  });

  test.each([
    ["cybersecurity companies that have raised a series A", "Halcyon Cyber", "Halcyon Cyberworks"],
    ["fintech companies that have raised a seed round", "Ledgerly", "Ledgerly Financial"],
    ["climate companies that have raised a series B", "Gridlark", "Gridlark Energy"],
  ])("no decoy outranks its real namesake: %s", async (q, real, decoy) => {
    const r = (await run(q)).body;
    const a = r.results.find((x: any) => x.name === real);
    const d = r.results.find((x: any) => x.name === decoy);
    expect(a).toBeDefined();
    expect(d).toBeDefined();
    expect(d.stale).toBe(true);
    expect(a.rank).toBeLessThan(d.rank);
  });

  test("a sentence with no recognised criterion is refused", async () => {
    expect((await run("show me something interesting")).status).toBe(422);
    expect((await run("x")).status).toBe(422);
  });
});

describe("living profile", () => {
  test("freshness, per-field confidence and what changed since the refresh", async () => {
    const p = (await j(company(mk("/x", fresh()), ids("c03")))).body;
    expect(p.company.name).toBe("Quillgate");
    expect(p.freshness.label).toBe("fresh");
    expect(p.fields.every((f: any) => f.value === null || (f.confidence > 0 && f.evidence.source))).toBe(true);
    expect(p.changes.website_added.length).toBe(1);
    expect(p.timeline[0].date >= p.timeline[p.timeline.length - 1].date).toBe(true);
    const old = (await j(company(mk("/x", fresh()), ids("c38")))).body;
    expect(old.freshness.label).toBe("stale");
    expect(old.changes.website_added).toEqual([]);
    expect((await j(company(mk("/x", fresh()), ids("nope")))).status).toBe(404);
  });
});

describe("CRM enrichment", () => {
  test("the sample CSV fills at least 10 fields and routes at least 3 to review", async () => {
    const s = fresh();
    const r = (await j(crmPost(mk("/api/crm", s, "fund-a", { sample: true })))).body;
    expect(r.summary.rows).toBe(20);
    expect(r.summary.filled).toBeGreaterThanOrEqual(10);
    expect(r.summary.review + r.summary.not_found).toBeGreaterThanOrEqual(3);
    const q = (await j(queue(mk("/api/queue", s)))).body.items;
    expect(q.length).toBe(r.summary.review + r.summary.not_found);
    const filled = r.rows.flatMap((x: any) => [x.fields.stage, x.fields.hq]).filter((f: any) => f.status === "filled");
    for (const f of filled) {
      expect(f.evidence.source).toBeTruthy();
      expect(f.confidence).toBeGreaterThanOrEqual(0.7);
    }
    const decoy = r.rows.find((x: any) => x.name.startsWith("Halcyon Cyberworks"));
    expect(decoy.fields.stage.status).toBe("review");
    const unknown = r.rows.find((x: any) => x.name === "Zephyrine Robotics");
    expect(unknown.match).toBeNull();
    expect(unknown.fields.stage.status).toBe("not_found");
    expect(r.rows.find((x: any) => x.name === "Lumen Diagnostics").fields.hq.status).toBe("given");
  });

  test("review: approve, correct, reject and the guards", async () => {
    const s = fresh();
    await crmPost(mk("/api/crm", s, "fund-a", { sample: true }));
    const items = (await j(queue(mk("/api/queue", s)))).body.items;
    const proposed = items.find((q: any) => q.proposed);
    const absent = items.find((q: any) => !q.proposed);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: absent.key, action: "approve" })))).status).toBe(422);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: absent.key, action: "correct", value: " " })))).status).toBe(422);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: absent.key, action: "correct", value: "Series A" })))).status).toBe(200);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: proposed.key, action: "approve" })))).status).toBe(200);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: proposed.key, action: "approve" })))).status).toBe(409);
    expect((await j(review(mk("/api/review", s, "fund-a", { key: "99:zz", action: "reject" })))).status).toBe(404);
    const rows = (await j(crm(mk("/api/crm", s)))).body.rows;
    expect(rows.flatMap((x: any) => [x.fields.stage, x.fields.hq]).some((f: any) => f.status === "corrected" && f.value === "Series A")).toBe(true);
  });

  test("a malformed upload is refused", async () => {
    const s = fresh();
    expect((await j(crmPost(mk("/api/crm", s, "fund-a", { csv: "a,b\n1,2" })))).status).toBe(422);
    expect((await j(crmPost(mk("/api/crm", s, "fund-a", {})))).status).toBe(422);
  });
});

describe("fund isolation", () => {
  test("Fund B cannot read Fund A rows, queue or audit", async () => {
    const s = fresh();
    await crmPost(mk("/api/crm", s, "fund-a", { sample: true }));
    await run(Q, s);
    const a = (await j(crm(mk("/api/crm", s, "fund-a")))).body;
    const b = (await j(crm(mk("/api/crm", s, "fund-b")))).body;
    expect(a.rows).toHaveLength(20);
    expect(b.rows.map((r: any) => r.name)).toEqual(["Brightmint", "Sunmoss", "Buildfern"]);
    const aNames = new Set(a.rows.map((r: any) => r.name));
    expect(b.rows.some((r: any) => aNames.has(r.name))).toBe(false);
    const bq = (await j(queue(mk("/api/queue", s, "fund-b")))).body.items;
    expect(bq.every((q: any) => !aNames.has(q.company))).toBe(true);
    const bAudit = (await j(audit(mk("/api/audit", s, "fund-b")))).body;
    const aAudit = (await j(audit(mk("/api/audit", s, "fund-a")))).body;
    expect(aAudit.entries.some((e: any) => e.action === "search")).toBe(true);
    expect(bAudit.entries.some((e: any) => e.action === "search" || e.target.includes("sample-crm"))).toBe(false);
    expect((await j(crm(mk("/api/crm", s, "fund-c")))).status).toBe(404);
  });

  test("two visitor sessions of the same fund do not share state", async () => {
    const s1 = fresh(), s2 = fresh();
    await crmPost(mk("/api/crm", s1, "fund-a", { sample: true }));
    expect((await j(crm(mk("/api/crm", s2, "fund-a")))).body.rows).toHaveLength(0);
  });
});

describe("audit chain", () => {
  test("verifies, and fails after one row is tampered", async () => {
    const s = fresh();
    await crmPost(mk("/api/crm", s, "fund-a", { sample: true }));
    await run(Q, s);
    const ok = (await j(audit(mk("/api/audit", s)))).body;
    expect(ok.chain_ok).toBe(true);
    expect(ok.entries.length).toBeGreaterThan(10);
    const mine = store.rows.filter((r) => r.tenant === `fund-a~${s}`);
    const victim = mine[Math.floor(mine.length / 2)];
    victim.detail = { ...victim.detail, tampered: true };
    expect((await j(audit(mk("/api/audit", s)))).body.chain_ok).toBe(false);
  });
});
