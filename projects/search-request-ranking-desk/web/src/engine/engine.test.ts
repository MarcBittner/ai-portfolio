import { describe, expect, it } from "vitest";
import { checkClaims, saferWording, acceptModelWording } from "./claims";
import { parseFeatures, parseRequests, parseResults, parseRows } from "./csv";
import { ctrAt, factorFor, forecast, isBranded, pageKey, parseRates, TOP_RATES } from "./forecast";
import { buildPlan, choose, costsOfYes } from "./plan";
import { readResult } from "./results";
import type { Desk, Kind, QueryRow, WorkRequest } from "./types";

const A = "https://www.site.example/a";
const B = "https://www.site.example/b";
const P = "https://shop.site.example/products/p";

const row = (query: string, page: string, clicks: number, impressions: number, position: number, prior: number | null = null): QueryRow =>
  ({ query, page: pageKey(page), clicks, impressions, position, prior });
const req = (kind: Kind, pages: string[], over: Partial<WorkRequest> = {}): WorkRequest => ({
  id: over.id ?? kind, title: kind, from: "", kind, pages: pages.map(pageKey), wording: "How sleep works", sells: false,
  days: { dev: 0, content: 1, seo: 0 }, terms: [], pinned: false, ...over,
});
const desk = (over: Partial<Desk> = {}): Desk => ({
  rows: [], features: {}, requests: [], learned: [],
  settings: {
    brandTerms: ["quill"], shopHost: "shop.site.example", articleVisit: 0.12, shopConversion: 2.5, orderValue: 40, speedLift: 4,
    smallValue: 0, capacity: { dev: 10, content: 10, seo: 10 }, aioUncited: 0.55, aioCited: 0.75, topRates: TOP_RATES,
  }, ...over,
});

describe("expected outcome, worked out by hand", () => {
  it("reads the click curve between the listed positions", () => {
    expect(ctrAt(1)).toBeCloseTo(0.28);
    expect(ctrAt(3.5)).toBeCloseTo(0.085);
    expect(ctrAt(25)).toBeCloseTo(0.0025);
    expect(ctrAt(80)).toBeCloseTo(0.001);
  });
  it("uses the reader's own click rates, and scales the deeper positions with them", () => {
    const own = parseRates("56, 30, 20, 14, 10, 8, 6, 5, 4, 3.6");
    expect(ctrAt(3.5, own)).toBeCloseTo(0.17);
    expect(ctrAt(25, own)).toBeCloseTo(0.005);
    const d = desk({ rows: [row("q", A, 0, 10000, 8)] });
    d.settings.topRates = own;
    expect(forecast(req("refresh", [A]), d).full).toBeCloseTo(500);
    expect(() => parseRates("5, 9, 1, 1, 1, 1, 1, 1, 1, 1")).toThrow(/none higher/);
    expect(() => parseRates("28, 15")).toThrow(/10 percentages/);
  });
  it("gives a title rewrite half of the gap to the normal click rate, and less under an AI Overview", () => {
    const d = desk({ rows: [row("magnesium", A, 400, 10000, 3)] });
    expect(forecast(req("title", [A]), d).full).toBeCloseTo(300);
    expect(forecast(req("title", [A]), { ...d, features: { magnesium: { aio: true, cited: false } } }).full).toBeCloseTo(75);
  });
  it("gives a title rewrite nothing when the page already earns its clicks", () => {
    expect(forecast(req("title", [A]), desk({ rows: [row("magnesium", A, 1200, 10000, 3)] })).full).toBe(0);
  });
  it("moves a refreshed page three places, never above third, and only from positions 4 to 20", () => {
    const f = (p: number) => forecast(req("refresh", [A]), desk({ rows: [row("q", A, 0, 10000, p)] })).full;
    expect(f(8)).toBeCloseTo(250);
    expect(f(4)).toBeCloseTo(300);
    expect(f(2)).toBe(0);
    expect(f(21)).toBe(0);
  });
  it("credits a merge only for searches the pages split between them", () => {
    const d = desk({ rows: [row("q", A, 0, 4000, 6), row("q", B, 0, 6000, 9), row("alone", A, 0, 9000, 6)] });
    expect(forecast(req("merge", [A, B]), d).full).toBeCloseTo(320);
  });
  it("wins back 60 percent of the clicks lost since the earlier period", () => {
    const f = forecast(req("restore", [A]), desk({ rows: [row("q", A, 200, 9000, 9, 1000)] }));
    expect(f.full).toBeCloseTo(480);
    expect(f.visits).toBeCloseTo(384);
    expect(f.value).toBeCloseTo(253.44);
  });
  it("asks for the earlier period rather than guessing a loss", () => {
    const f = forecast(req("restore", [A]), desk({ rows: [row("q", A, 200, 9000, 9)] }));
    expect(f.full).toBe(0);
    expect(f.warnings.join()).toMatch(/earlier period/);
  });
  it("values an AI citation only where an AI Overview shows and leaves the site out", () => {
    const rows = [row("q", A, 0, 10000, 2)];
    expect(forecast(req("citation", [A]), desk({ rows, features: { q: { aio: true, cited: false } } })).full).toBeCloseTo(300);
    expect(forecast(req("citation", [A]), desk({ rows, features: { q: { aio: true, cited: true } } })).full).toBe(0);
    expect(forecast(req("citation", [A]), desk({ rows })).full).toBe(0);
  });
  it("starts a new page at position nine, and refuses one the site already answers", () => {
    const r = req("new", [B], { terms: [{ query: "q", searches: 5000 }] });
    expect(forecast(r, desk()).full).toBeCloseTo(100);
    const f = forecast(r, desk({ rows: [row("q", A, 10, 900, 7)] }));
    expect(f.full).toBe(0);
    expect(f.warnings.join()).toMatch(/already ranks/);
  });
  it("counts page speed as shop sales, never as visits", () => {
    const f = forecast(req("speed", [P]), desk({ rows: [row("q", P, 1000, 9000, 3)] }));
    expect(f.visits).toBe(0);
    // 1000 visits x $1.00 x 4% x 0.5 record = $20 a month, $5 a week, 22 weeks
    expect(f.value).toBeCloseTo(110);
    expect(forecast(req("speed", [A]), desk({ rows: [row("q", A, 1000, 9000, 3)] })).value).toBe(0);
  });
  it("leaves out people who already searched for the brand", () => {
    expect(isBranded("Quill magnesium", ["quill"])).toBe(true);
    expect(isBranded("magnesium", ["quill"])).toBe(false);
    expect(isBranded("carbon steel", ["rbo"])).toBe(false);
    const f = forecast(req("title", [A]), desk({ rows: [row("quill", A, 900, 100000, 1), row("q", A, 100, 1000, 3)] }));
    expect(f.full).toBe(0);
    expect(f.brandedShare).toBeCloseTo(0.9);
  });
  it("drops searches a product page may not answer", () => {
    const rows = [row("berberine for diabetes", P, 0, 10000, 8), row("berberine capsules", P, 0, 10000, 8)];
    expect(forecast(req("refresh", [P]), desk({ rows })).full).toBeCloseTo(250);
  });
  it("moves the success rate a third of the way for one measured result", () => {
    expect(factorFor("title", [])).toBeCloseTo(0.6);
    expect(factorFor("title", [{ change: "x", kind: "title", ratio: 0 }])).toBeCloseTo(0.4);
    expect(factorFor("title", [{ change: "x", kind: "title", ratio: 9 }])).toBeCloseTo((1.2 + 2) / 3);
    expect(factorFor("title", [{ change: "x", kind: "merge", ratio: 0 }])).toBeCloseTo(0.6);
  });
});

describe("claims check", () => {
  const level = (t: string, product = true) => checkClaims(t, product).level;
  it("stops disease claims beside a product", () => {
    for (const t of ["Berberine that reverses insulin resistance", "Magnesium to treat migraines", "Lowers blood pressure in days",
      "Vitamin D for diabetes", "The natural alternative to Ozempic", "Guaranteed better sleep"]) expect(level(t), t).toBe("stop");
  });
  it("allows structure and function wording with the disclaimer", () => {
    expect(level("Supports healthy blood pressure already in the normal range")).toBe("disclaimer");
    expect(level("Magnesium glycinate powder, 60 servings")).toBe("clear");
    expect(level("A sweet treat with no sugar")).toBe("clear");
  });
  it("sends a condition on an article to medical review, but always stops replacing a drug", () => {
    expect(level("Early signs of fatty liver", false)).toBe("review");
    expect(level("Take this instead of metformin", false)).toBe("stop");
    expect(level("Side effects of drugs like metformin", false)).not.toBe("stop");
    expect(level("What breaks a fast", false)).toBe("clear");
    expect(level("", false)).toBe("review");
  });
  it("does not trip over the standard disclaimer, but still reads what is next to it", () => {
    const d = "This product is not intended to diagnose, treat, cure, or prevent any disease.";
    expect(level(`Supports restful sleep. ${d}`)).toBe("disclaimer");
    expect(level(`Cures insomnia. ${d}`)).toBe("stop");
  });
  it("offers wording that passes its own check", () => {
    for (const t of ["Berberine that reverses insulin resistance", "Cures cancer", "The natural alternative to Ozempic", "Guaranteed sleep", "Milk thistle for fatty liver"])
      expect(level(saferWording(t, true)), t).toBe("disclaimer");
    expect(saferWording("Berberine that reverses insulin resistance", true)).toBe("Berberine: supports healthy blood sugar already in the normal range");
    expect(level(saferWording("Take this instead of metformin", false), false)).not.toBe("stop");
  });
  it("refuses model wording that fails the same check", () => {
    const was = "Berberine that reverses insulin resistance";
    expect(acceptModelWording("Berberine helps fight diabetes", was, true)).toMatch(/claims check/);
    expect(acceptModelWording("Supports restful sleep", was, true)).toMatch(/subject/);
    expect(acceptModelWording(`Berberine ${"x".repeat(120)}`, was, true)).toMatch(/long/);
    expect(acceptModelWording("Berberine supports healthy metabolism", was, true)).toBe("");
  });
});

describe("choosing the month", () => {
  const item = (id: string, value: number, dev: number) => ({ id, value, days: { dev, content: 0, seo: 0 } });
  const cap = { dev: 10, content: 0, seo: 0 };
  it("finds the best set, not the first that fits", () => {
    const items = [item("a", 66, 6), item("b", 50, 5), item("c", 50, 5)];
    expect(choose(items, cap, []).ids.sort()).toEqual(["b", "c"]);
    expect(choose(items, cap, ["a"])).toEqual({ ids: ["a"], value: 66, fits: true });
  });
  it("says when the forced work alone does not fit", () => {
    expect(choose([item("a", 66, 6), item("b", 50, 5)], cap, ["a", "b"]).fits).toBe(false);
  });
  it("respects every team's limit at once", () => {
    const items = [{ id: "x", value: 10, days: { dev: 1, content: 2, seo: 0 } }, { id: "y", value: 9, days: { dev: 1, content: 0, seo: 0 } }];
    expect(choose(items, { dev: 2, content: 1, seo: 0 }, []).ids).toEqual(["y"]);
  });

  const rows = [row("q1", A, 0, 10000, 8), row("q2", B, 0, 4000, 8), row("cap", P, 0, 10000, 8)];
  it("prices saying yes: what is lost and what is pushed out", () => {
    const d = desk({ rows, requests: [req("refresh", [A], { id: "r1" }), req("refresh", [B], { id: "r2" })] });
    d.settings.capacity.content = 1;
    const plan = buildPlan(d);
    expect(plan.entries.map((e) => [e.id, e.status])).toEqual([["r1", "now"], ["r2", "wait"]]);
    const yes = costsOfYes(d).r2;
    // 250 and 100 visits a month at 0.5, a quarter of that a week, 20 weeks, $0.12 each
    expect(yes.lost).toBeCloseTo(75 - 30);
    expect(yes.out).toEqual(["r1"]);
    d.requests[1].pinned = true;
    expect(buildPlan(d).entries[0].id).toBe("r2");
  });
  it("counts one gain once when two requests chase the same search on the same page", () => {
    const d = desk({ rows, requests: [req("refresh", [A], { id: "r1" }), req("refresh", [A], { id: "r2", days: { dev: 0, content: 3, seo: 0 } })] });
    const plan = buildPlan(d);
    expect(plan.value).toBeCloseTo(75);
    expect(plan.entries.find((e) => e.id === "r2")!.status).toBe("none");
  });
  it("holds a claim even when a director forces it, and frees it once reworded", () => {
    const held = req("refresh", [P], { id: "h", wording: "Reverses insulin resistance", pinned: true });
    const d = desk({ rows, requests: [held] });
    expect(buildPlan(d).entries[0].status).toBe("held");
    held.wording = "Supports healthy blood sugar already in the normal range";
    expect(buildPlan(d).entries[0].status).toBe("now");
  });
  it("bundles small jobs of one sort and saves half a day for each one after the first", () => {
    const d = desk({ rows, requests: [req("refresh", [A], { id: "r1" }), req("refresh", [B], { id: "r2" })] });
    d.settings.smallValue = 100;
    const e = buildPlan(d).entries;
    expect(e).toHaveLength(1);
    expect(e[0].days.content).toBe(1.5);
    expect(e[0].value).toBeCloseTo(105);
  });
  it("adds a review day when a condition is named on an article", () => {
    const d = desk({ rows, requests: [req("refresh", [A], { wording: "Signs of fatty liver" })] });
    expect(buildPlan(d).entries[0].days.content).toBe(2);
  });
  it("never schedules work for a team with no days", () => {
    const d = desk({ rows, requests: [req("refresh", [A])] });
    d.settings.capacity.content = 0;
    expect(buildPlan(d).entries[0].status).toBe("wait");
  });
});

describe("reading a result", () => {
  const weeks = (before: [number, number, number][], after: [number, number, number][]) =>
    [...before.map((w) => ({ phase: "before" as const, branded: w[0], changed: w[1], comparison: w[2] })),
      ...after.map((w) => ({ phase: "after" as const, branded: w[0], changed: w[1], comparison: w[2] }))];
  it("splits the change into brand, market and the work, and the parts add up", () => {
    const r = readResult({ change: "x", kind: "title", forecast: 80,
      weeks: weeks([[10, 100, 200], [10, 100, 200], [10, 100, 200], [10, 100, 200]], [[50, 120, 220], [50, 120, 220], [50, 120, 220], [50, 120, 220]]) });
    expect(r.brand).toBeCloseTo(160);
    expect(r.market).toBeCloseTo(40);
    expect(r.work).toBeCloseTo(40);
    expect(r.total).toBeCloseTo(240);
    expect(r.ratio).toBeCloseTo(0.5);
    expect(r.verdict).toBe("worked");
  });
  it("sees a win inside a falling market", () => {
    const r = readResult({ change: "x", kind: "refresh", forecast: 100,
      weeks: weeks([[0, 100, 100], [0, 102, 100], [0, 98, 100], [0, 100, 100]], [[0, 90, 70], [0, 90, 70], [0, 90, 70], [0, 90, 70]]) });
    expect(r.total).toBeCloseTo(-40);
    expect(r.work).toBeCloseTo(80);
    expect(r.verdict).toBe("worked");
  });
  it("does not call normal wobble a win", () => {
    const r = readResult({ change: "x", kind: "title", forecast: 100,
      weeks: weeks([[0, 80, 100], [0, 120, 100], [0, 85, 100], [0, 115, 100]], [[0, 118, 100], [0, 90, 100], [0, 112, 100], [0, 96, 100]]) });
    expect(r.verdict).toBe("unclear");
  });
  it("will not read three weeks", () => {
    expect(() => readResult({ change: "x", kind: "title", forecast: 1, weeks: weeks([[0, 1, 1], [0, 1, 1], [0, 1, 1], [0, 1, 1]], [[0, 1, 1]]) })).toThrow(/4 full weeks/);
  });
});

describe("the reader's own files", () => {
  it("takes a search export with quotes, thousands, tabs and mixed page spellings, and adds up repeats", () => {
    const r = parseRows('Query,Page,Clicks,Impressions,Position\n"salt, water",https://X.example/A/?utm_source=x,"1,000","10,000",4\n"salt, water",http://x.example/A,0,10000,8\n');
    expect(r).toEqual([{ query: "salt, water", page: "x.example/A", clicks: 1000, impressions: 20000, position: 6, prior: null }]);
    expect(parseRows("query\tpage\tclicks\timpressions\tposition\nq\tx.example/a\t1\t2\t3")).toHaveLength(1);
  });
  it("names the line that is wrong", () => {
    expect(() => parseRows("query,page\na,b")).toThrow(/clicks/);
    expect(() => parseRows("query,page,clicks,impressions,position\nq,x.example/a,5,2,3")).toThrow(/line 2.*more clicks/i);
    expect(() => parseRows("query,page,clicks,impressions,position\nq,x.example/a,abc,2,3")).toThrow(/line 2/i);
    expect(() => parseRows("")).toThrow(/empty/i);
    expect(() => parseRequests("title,kind,pages,dev,content,seo\nA,magic,x.example/a,1,1,1")).toThrow(/line 2.*magic/i);
    expect(() => parseRequests("title,kind,pages,dev,content,seo\nA,title,x.example/a,-1,1,1")).toThrow(/line 2/i);
    expect(() => parseRequests("title,kind,pages,dev,content,seo\nA,title,x.example/a,0,0,0")).toThrow(/no team days/i);
    expect(() => parseFeatures("query,ai_overview,cited\nq,maybe,no")).toThrow(/line 2/i);
    expect(() => parseResults("change,kind,forecast,week,phase,branded,changed,comparison\nx,title,10,1,during,1,1,1")).toThrow(/line 2/i);
  });
});
