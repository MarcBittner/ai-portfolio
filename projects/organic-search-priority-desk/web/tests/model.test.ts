import { describe, expect, it } from "vitest";
import { decompose, diagnose, fitCurve, isBranded } from "../src/core/model";
import { defaults } from "../src/core/types";

const curve = { a: 0.3, b: 1, source: "default" as const, bins: 0 };
const c = (impressions: number, clicks: number, position: number) => ({ impressions, clicks, position });
const parts = (d: ReturnType<typeof decompose>) => [d.demand, d.ranking, d.ai, d.snippet].map((n) => Math.round(n * 100) / 100 + 0);

describe("why clicks moved, worked out by hand", () => {
  it("fewer searches at the same position is demand", () => {
    expect(parts(decompose(c(1000, 100, 3), c(800, 80, 3), curve, false))).toEqual([-20, 0, 0, 0]);
  });
  it("position 2 to 4 halves the expected click rate, so the loss is ranking", () => {
    expect(parts(decompose(c(1000, 120, 2), c(1000, 60, 4), curve, false))).toEqual([0, -60, 0, 0]);
  });
  it("same position, fewer clicks, new AI answer: the AI answer took them", () => {
    expect(parts(decompose(c(1000, 200, 1), c(1000, 120, 1), curve, true))).toEqual([0, 0, -80, 0]);
  });
  it("same position, fewer clicks, no AI answer: the snippet lost them", () => {
    expect(parts(decompose(c(1000, 200, 1), c(1000, 120, 1), curve, false))).toEqual([0, 0, 0, -80]);
  });
  it("mixed causes still add up to the real change", () => {
    // demand 200 x 20% = +40; ranking 1200 x 20% x (0.5 - 1) = -120; rest 90 - 120 = -30
    expect(parts(decompose(c(1000, 200, 2), c(1200, 90, 4), curve, false))).toEqual([40, -120, 0, -30]);
  });
  it("searches that vanish because the page fell to page two are a ranking loss, not demand", () => {
    // 400 x 5% x 0.5 - 50 = -40; rest 5 - 10 = -5
    expect(parts(decompose(c(1000, 50, 8), c(400, 5, 16), curve, false))).toEqual([0, -40, 0, -5]);
  });
  it("a query that left the results is a ranking loss", () => {
    expect(parts(decompose(c(500, 40, 5), null, curve, false))).toEqual([0, -40, 0, 0]);
  });
  it("adds up for a row that had no clicks before", () => {
    expect(parts(decompose(c(1000, 0, 9), c(1000, 50, 3), curve, false))).toEqual([0, 50, 0, 0]);
  });
});

describe("the click curve", () => {
  const row = (position: number, ctr: number) => ({ page: "/p", query: "q" + position, impressions: 10000, clicks: 10000 * ctr, position });
  it("recovers the curve that made the rows", () => {
    const got = fitCurve([1, 2, 3, 4, 5, 6, 8].map((p) => row(p, 0.24 / p ** 1.2)));
    expect(got.source).toBe("fitted");
    expect(got.a).toBeCloseTo(0.24, 2);
    expect(got.b).toBeCloseTo(1.2, 2);
  });
  it("falls back when there are too few positions or the fit makes no sense", () => {
    expect(fitCurve([row(1, 0.2), row(2, 0.1)]).source).toBe("default");
    expect(fitCurve([1, 2, 3, 4, 5, 6].map((p) => row(p, 0.01 * p))).source).toBe("default");
  });
});

describe("diagnosis", () => {
  it("keeps branded and hidden queries out of the causes", () => {
    const prev = [
      { page: "/learn/a", query: "salt", clicks: 100, impressions: 1000, position: 3 },
      { page: "/learn/a", query: "acme salt", clicks: 50, impressions: 100, position: 1 },
      { page: "/learn/a", query: "", clicks: 30, impressions: 300, position: 5 },
    ];
    const cur = [
      { page: "/learn/a", query: "salt", clicks: 80, impressions: 800, position: 3 },
      { page: "/learn/a", query: "acme salt", clicks: 90, impressions: 180, position: 1 },
      { page: "/learn/a", query: "", clicks: 20, impressions: 200, position: 5 },
    ];
    const d = diagnose({ prev, cur, tracker: [], revenue: [] }, { ...defaults, brandTerms: ["acme"] });
    expect(d.totals).toMatchObject({ before: 180, now: 190, brandedBefore: 50, brandedNow: 90, openBefore: 100, openNow: 80, hiddenBefore: 30, hiddenNow: 20 });
    expect(Math.round(d.causes.demand)).toBe(-20);
  });
  it("matches brand terms on word edges", () => {
    expect(isBranded("acme salt", ["acme"])).toBe(true);
    expect(isBranded("acmeology", ["acme"])).toBe(false);
    expect(isBranded("a.c+me", ["a.c+me"])).toBe(true);
    expect(isBranded("anything", ["", " "])).toBe(false);
  });
  it("uses revenue per visit for a shop page with enough visits, else the shop figure", () => {
    const r = (page: string) => ({ page, query: "x", clicks: 10, impressions: 100, position: 3 });
    const rows = ["/products/a", "/products/b", "/learn/c"].map(r);
    const d = diagnose({ prev: rows, cur: rows, tracker: [], revenue: [{ page: "/products/a", sessions: 200, revenue: 500 }, { page: "/products/b", sessions: 5, revenue: 500 }] }, { ...defaults, shopClickValue: 2, articleClickValue: 0.1 });
    expect(d.pages.map((p) => [p.page, p.clickValue]).sort()).toEqual([["/learn/c", 0.1], ["/products/a", 2.5], ["/products/b", 2]]);
  });
});
