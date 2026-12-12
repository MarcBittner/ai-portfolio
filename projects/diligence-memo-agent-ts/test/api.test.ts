import { GET as audit } from "@/app/api/audit/route";
import { GET as bundle } from "@/app/api/bundle/route";
import { GET as pageRoute } from "@/app/api/doc/[id]/page/[n]/route";
import { GET as evalRoute } from "@/app/api/eval/route";
import { POST as ask } from "@/app/api/ask/route";
import { POST as extract } from "@/app/api/extract/route";
import { POST as memo } from "@/app/api/memo/route";
import { GET as queue } from "@/app/api/queue/route";
import { POST as review } from "@/app/api/review/route";
import { GET as search } from "@/app/api/search/route";
import { GET as health } from "@/app/health/route";
import { GUIDED_QUESTIONS } from "@/lib/corpus";
import { store } from "@/lib/state";

let n = 0;
const fresh = () => `s${++n}x${Date.now()}`;
const mk = (path: string, session: string, tenant?: string, body?: unknown) =>
  new Request(`http://t${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-session": session, ...(tenant ? { "x-tenant": tenant } : {}), "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
const j = async (r: Response | Promise<Response>) => {
  const res = await r;
  return { status: res.status, body: await res.json() };
};

describe("api", () => {
  test("health and bundle", async () => {
    expect((await j(health())).body.status).toBe("ok");
    const b = (await j(bundle(mk("/api/bundle", fresh())))).body;
    expect(b.docs).toHaveLength(8);
    expect(b.docs.some((d: any) => d.pages.some((p: any) => p.scan))).toBe(true);
    expect(b.docs.some((d: any) => d.pages.some((p: any) => Object.keys(p.redactions).length))).toBe(true);
  });

  test("PII never leaves the API", async () => {
    const r = await j(pageRoute(mk("/api/doc/D7/page/1", fresh()), { params: Promise.resolve({ id: "D7", n: "1" }) }));
    expect(JSON.stringify(r.body)).not.toContain("412-55-9087");
    expect(r.body.text).toContain("[SSN]");
    const missing = await j(pageRoute(mk("/x", fresh()), { params: Promise.resolve({ id: "D7", n: "9" }) }));
    expect(missing.status).toBe(404);
  });

  test("extract summary and review queue", async () => {
    const s = fresh();
    const r = (await j(extract(mk("/api/extract", s, undefined, {})))).body;
    expect(r.summary.total).toBe(17);
    expect(r.summary.established + r.summary.routed).toBe(17);
    expect(r.summary.routed).toBe(5);
    const items = (await j(queue(mk("/api/queue", s)))).body.items;
    const keys = items.map((q: any) => q.key);
    for (const k of ["lease_term", "purchase_option", "decommissioning_bond", "ground_rent"]) expect(keys).toContain(k);
    expect(items.find((q: any) => q.key === "lease_term").hint).toEqual({ doc: "D3", page: 1 });
  });

  test("an abstained question is queued once", async () => {
    const s = fresh();
    const r = (await j(ask(mk("/api/ask", s, undefined, { question: GUIDED_QUESTIONS[3] })))).body;
    expect(r.verdict).toBe("abstain");
    expect(r.queued).toBe("decommissioning_bond");
    await j(ask(mk("/api/ask", s, undefined, { question: GUIDED_QUESTIONS[3] })));
    const items = (await j(queue(mk("/api/queue", s)))).body.items.filter((q: any) => q.key === "decommissioning_bond");
    expect(items).toHaveLength(1);
    expect((await j(ask(mk("/api/ask", s, undefined, { question: "hi" })))).status).toBe(422);
  });

  test("a correction must cite a page, is audited and reaches the memo", async () => {
    const s = fresh();
    await j(extract(mk("/api/extract", s, undefined, {})));
    const bad = await j(review(mk("/api/review", s, undefined, { key: "lease_term", action: "correct", value: "45 years" })));
    expect(bad.status).toBe(422);
    const ok = await j(review(mk("/api/review", s, undefined, { key: "lease_term", action: "correct", value: "45 years", doc: "D3", page: 1, note: "read from the image" })));
    expect(ok.status).toBe(200);
    const claims = (await j(extract(mk("/api/extract", s, undefined, {})))).body.claims;
    const lt = claims.find((c: any) => c.term === "lease_term");
    expect([lt.status, lt.value]).toEqual(["corrected", "45 years"]);
    const a = (await j(audit(mk("/api/audit", s)))).body;
    expect(a.chain_ok).toBe(true);
    expect(a.entries.some((e: any) => e.action === "correct" && e.target === "lease_term")).toBe(true);
    const m = (await j(memo(mk("/api/memo", s, undefined, {})))).body;
    const rows = m.sections.flatMap((x: any) => x.rows);
    expect(rows.some((r: any) => r.text.includes("45 years") && r.text.includes("reviewer-corrected"))).toBe(true);
  });

  test("approve and confirm-absent rules", async () => {
    const s = fresh();
    await j(extract(mk("/api/extract", s, undefined, {})));
    const post = (b: object) => j(review(mk("/api/review", s, undefined, b))).then((r) => r.status);
    expect(await post({ key: "lease_term", action: "approve" })).toBe(422);
    expect(await post({ key: "ground_rent", action: "confirm_absent" })).toBe(422);
    expect(await post({ key: "ground_rent", action: "approve" })).toBe(200);
    expect(await post({ key: "purchase_option", action: "confirm_absent" })).toBe(200);
    expect(await post({ key: "nope", action: "approve" })).toBe(404);
  });

  test("the audit log detects tampering", async () => {
    const s = fresh();
    await j(extract(mk("/api/extract", s, undefined, {})));
    expect((await j(audit(mk("/api/audit", s)))).body.chain_ok).toBe(true);
    const row = store.rows.find((r) => r.tenant === `demo-fund~${s}`)!;
    row.actor = "mallory";
    expect((await j(audit(mk("/api/audit", s)))).body.chain_ok).toBe(false);
  });

  test("tenants are isolated", async () => {
    const s = fresh();
    await j(extract(mk("/api/extract", s, undefined, {})));
    const other = (path: string, body?: unknown) => mk(path, s, "other-fund", body);
    expect((await j(queue(other("/api/queue")))).body.items).toEqual([]);
    expect((await j(audit(other("/api/audit")))).body.entries).toEqual([]);
    expect((await j(pageRoute(other("/x"), { params: Promise.resolve({ id: "D1", n: "1" }) }))).status).toBe(404);
    expect((await j(bundle(other("/api/bundle")))).body.docs.map((d: any) => d.id)).toEqual(["X1"]);
    expect((await j(bundle(mk("/api/bundle", s, "nobody")))).status).toBe(404);
    expect((await j(review(other("/api/review", { key: "ground_rent", action: "approve" })))).status).toBe(404);
    const found = (await j(search(mk("/api/search?q=ground%20rent%20per%20acre", s, "other-fund")))).body.hits;
    expect(found.every((h: any) => h.doc === "X1")).toBe(true);
  });

  test("sessions do not share review state", async () => {
    const a = fresh();
    const b = fresh();
    await j(extract(mk("/api/extract", a, undefined, {})));
    await j(review(mk("/api/review", a, undefined, { key: "purchase_option", action: "confirm_absent" })));
    const qa = (await j(queue(mk("/api/queue", a)))).body.items.find((q: any) => q.key === "purchase_option");
    expect(qa.status).toBe("confirmed_absent");
    expect((await j(queue(mk("/api/queue", b)))).body.items).toEqual([]);
  });

  test("search returns cited passages with the three scores", async () => {
    const r = (await j(search(mk("/api/search?q=interconnection%20security%20letter%20of%20credit", fresh())))).body;
    expect(r.hits[0].doc).toBe("D4");
    expect(r.hits[0]).toEqual(expect.objectContaining({ page: expect.any(Number), fused: expect.any(Number), bm25: expect.any(Number), cosine: expect.any(Number) }));
    const typed = (await j(search(mk("/api/search?q=rent&type=ppa", fresh())))).body.hits;
    expect(typed.every((h: any) => h.type === "ppa")).toBe(true);
    expect((await j(search(mk("/api/search?q=x", fresh())))).status).toBe(422);
  });

  test("memo lists open items and never fills them", async () => {
    const m = (await j(memo(mk("/api/memo", fresh(), undefined, {})))).body;
    expect(m.open_items).toBe(5);
    const text = m.sections.flatMap((s: any) => s.rows).map((r: any) => r.text).join(" ");
    expect(text).toContain("Decommissioning bond amount: NOT FOUND");
    expect(text).not.toContain("Lease term: 40 years");
  });

  test("eval route and gate", async () => {
    const full = (await j(evalRoute(new Request("http://t/api/eval")))).body;
    expect(full.gate.passed).toBe(true);
    const broken = (await j(evalRoute(new Request("http://t/api/eval?variant=no_ocr_repair")))).body;
    expect(broken.gate.passed).toBe(false);
    expect(broken.slices.scanned.recall).toBe(0);
    expect((await j(evalRoute(new Request("http://t/api/eval?variant=zzz")))).status).toBe(422);
  });
});
