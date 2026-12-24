import { describe, expect, it } from "vitest";
import { briefText, writeBrief } from "../src/core/brief";
import { commit, datesFor, nextData, review, shippedWork, triedNotes } from "../src/core/cycle";
import { diagnose } from "../src/core/model";
import { buildPlan } from "../src/core/plan";
import { factsFor } from "../src/core/readout";
import { exampleRequest, sampleAfter, sampleRequests, sampleSettings, sampleText } from "../src/core/sample";
import { defaults } from "../src/core/types";
import type { Settings, WorkItem } from "../src/core/types";
import { allWork, evaluateAll, findWork, makeItem } from "../src/core/work";
import { load } from "../src/state";

const data = load(sampleText).data;
const d = diagnose(data, sampleSettings);
const planFor = (requests: WorkItem[], s: Settings = sampleSettings) => buildPlan(evaluateAll(allWork(findWork(d), requests), d, s), s.caps, s.batchBelow);
const line = (p: ReturnType<typeof planFor>, id: string) => p.lines.find((l) => l.id === id || l.members?.some((m) => m.id === id))!;
const site = "bramblewell.example";
const keto = `refresh:${site}/learn/keto-food-list`;
const sleep = `snippet:shop.${site}/products/magnesium-glycinate`;
const reworded = sampleRequests.map((r) => (r.id === sleep ? { ...r, wording: "Supports restful sleep" } : r));

describe("the guided path on the sample", () => {
  it("shows a good total that hides a non-branded loss, and causes that add up", () => {
    expect(d.totals.now).toBeGreaterThan(d.totals.before);
    expect(d.totals.openNow).toBeLessThan(d.totals.openBefore * 0.8);
    const c = d.causes;
    expect(c.demand + c.ranking + c.ai + c.snippet).toBeCloseTo(d.totals.openNow - d.totals.openBefore);
  });
  it("turns down the rewrite of the page whose position held, and points at the citation work", () => {
    const l = line(planFor([...sampleRequests, makeItem("refresh", [exampleRequest.page], { source: "request" })]), `refresh:${exampleRequest.page}`);
    expect(l.status).toBe("none");
    expect(l.reason).toMatch(/Position held.*AI answer/);
    expect(l.instead).toBe(`cite:${exampleRequest.page}`);
  });
  it("holds the disease claim, and lets it in once reworded at the cost of a lower item", () => {
    const before = planFor(sampleRequests);
    const after = planFor(reworded);
    expect(line(before, sleep).status).toBe("held");
    expect(line(after, sleep)).toMatchObject({ status: "go", rank: 2 });
    expect(line(before, "batch:snippet").status).toBe("go");
    expect(line(after, "batch:snippet").status).toBe("wait");
  });
  it("frees content hours when development hours are cut", () => {
    const p = planFor(sampleRequests, { ...sampleSettings, caps: { ...sampleSettings.caps, dev: 8 } });
    expect(line(p, `cite:${site}/learn/magnesium-deficiency-symptoms`).reason).toMatch(/development hours/);
    expect(line(p, `refresh:${site}/learn/electrolytes-on-keto`).status).toBe("go");
  });
  it("no plan ever spends more than a team has", () => {
    for (const dev of [0, 3, 8, 24, 400]) {
      const p = planFor(reworded, { ...sampleSettings, caps: { ...sampleSettings.caps, dev } });
      for (const k of ["dev", "content", "claims", "seo"] as const) expect(p.used[k]).toBeLessThanOrEqual(p.caps[k]);
    }
  });
  it("sees through a refresh that only rode the season, lowers its rate and does not offer it again", () => {
    const c = commit(planFor(reworded), d, sampleSettings.launchBy);
    const a = sampleAfter(data.prev, data.cur, data.tracker, shippedWork(c));
    const next = nextData(data, a.cur, a.tracker);
    const later = diagnose(next, sampleSettings);
    const r = review(c, later, a.tracker, sampleSettings.rates);
    const x = r.results.find((y) => y.item.id === keto)!;
    expect(x.raw / x.before).toBeGreaterThan(1.25);
    expect(x.verdict).toBe("none");
    expect(r.rates.refresh).toBeLessThan(0.27);
    const again = buildPlan(evaluateAll(findWork(later), later, { ...sampleSettings, rates: r.rates }, triedNotes(r, c.dates.launch)), sampleSettings.caps, 40);
    expect(again.lines.find((l) => l.id === keto)).toMatchObject({ status: "none" });
    expect(again.lines.find((l) => l.id === keto)!.reason).toMatch(/no effect/);
  });
});

it("a request for a page that exists already is refused with the rival's position", () => {
  const l = line(planFor([makeItem("new", [`${site}/learn/x`], { source: "request", wording: "Electrolytes for keto", searches: 9000 })]), `new:${site}/learn/x`);
  expect(l.status).toBe("none");
  expect(l.reason).toMatch(/\/learn\/electrolytes-on-keto already ranks at 5\.6/);
  expect(l.instead).toMatch(/electrolytes-on-keto/);
});

it("measures from the Monday after launch for 28 days", () => {
  expect(datesFor("2026-12-11")).toEqual({ launch: "2026-12-11", from: "2026-12-14", to: "2027-01-10" });
  expect(datesFor("2026-12-14").from).toBe("2026-12-21");
  expect(datesFor("").from).toMatch(/^\d{4}-/);
});

it("works on a small export with nothing else, and writes every brief", () => {
  const texts = {
    prev: "page,query,clicks,impressions,position\n/a,salt tips,100,1000,3\n/b,salt tips,40,900,6\n/products/s,salt pills,50,1000,5",
    cur: "page,query,clicks,impressions,position\n/a,salt tips,40,1000,7\n/b,salt tips,30,900,8",
    tracker: "", revenue: "",
  };
  const small = load(texts).data;
  const dd = diagnose(small, defaults);
  const p = buildPlan(evaluateAll(findWork(dd), dd, defaults), defaults.caps, 0);
  expect(p.lines.map((l) => l.type)).toEqual(expect.arrayContaining(["restore", "refresh"]));
  for (const l of [...p.lines, ...planFor(reworded).lines]) expect(briefText(writeBrief(l, l.pages[0].startsWith("/") ? dd : d, datesFor("2026-12-11")))).toMatch(/Outcome/);
});

it("sends no row of the export with the readout", () => {
  const body = JSON.stringify(factsFor(d, planFor(sampleRequests), sampleSettings, datesFor("2026-12-11"), null));
  for (const q of data.cur.filter((r) => r.query).map((r) => r.query)) if (q !== "bramblewell") expect(body.includes(`"${q}"`)).toBe(false);
  expect(body.length).toBeLessThan(20_000);
});

it("ranks fifty thousand rows without a pause anyone would notice", () => {
  const rows = (shift: number) => Array.from({ length: 50_000 }, (_, i) => ({ page: `/learn/p${i % 2500}`, query: `word${i % 9000} topic${i % 7}`, clicks: 20 + (i % 50), impressions: 1000, position: 1 + ((i + shift) % 15) }));
  const start = performance.now();
  const big = diagnose({ prev: rows(0), cur: rows(2), tracker: [], revenue: [] }, defaults);
  buildPlan(evaluateAll(findWork(big), big, defaults), defaults.caps, 40);
  expect(performance.now() - start).toBeLessThan(5000);
});
