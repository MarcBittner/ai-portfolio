import { describe, expect, it } from "vitest";
import de from "../src/markets/de.json";
import us from "../src/markets/us.json";
import { compareMarkets, quantities } from "../src/compare";

describe("two markets", () => {
  it("have the same sentences, none empty", () => {
    expect(compareMarkets(us, de)).toEqual([]);
  });

  it("catches a missing sentence", () => {
    const { "dial.body": _gone, ...short } = de;
    expect(compareMarkets(us, short).join()).toContain("dial.body");
  });

  it("reads units and converts them", () => {
    expect(quantities("1 lb 9 oz")[0]).toMatchObject({ kind: "mass" });
    expect(quantities("1 lb 9 oz")[0]!.value).toBeCloseTo(708.7, 0);
    expect(quantities("6,5 cm")[0]!.value).toBe(65);
    expect(quantities("at 9 p.m.")[0]).toEqual({ kind: "clock", value: 21 });
    expect(quantities("um 21 Uhr")[0]).toEqual({ kind: "clock", value: 21 });
    expect(quantities("March 5, 2027")).toEqual(quantities("5. März 2027"));
    expect(quantities("8.7 × 5.5 × 2.6 in").map((q) => Math.round(q.value))).toEqual([221, 140, 66]);
  });

  it("catches a number that differs in substance", () => {
    const wrong = { ...de, "home.body": de["home.body"].replace("710 g", "810 g") };
    expect(compareMarkets(us, wrong).join()).toContain("home.body");
    const hours = { ...de, "part.battery": de["part.battery"].replace("24", "42") };
    expect(compareMarkets(us, hours).join()).toContain("part.battery");
  });

  it("states tax the way each market expects", () => {
    expect(us.price).toMatch(/^\$\d+$/);
    expect(us["price.note"]).toMatch(/before sales tax/i);
    expect(de.price).toMatch(/^\d+ €$/);
    expect(de["price.note"]).toMatch(/inkl\. MwSt/);
    const wrong = { ...de, "price.note": "zzgl. MwSt." };
    expect(compareMarkets(us, wrong).join()).toContain("price.note");
  });

  it("has German headlines about a third longer", () => {
    const len = (m: Record<string, string>) =>
      ["dial.title", "inside.title", "home.title"].reduce((n, k) => n + m[k]!.length, 0);
    expect(len(de) / len(us)).toBeGreaterThan(1.25);
  });

  it("spells the American page the American way", () => {
    expect(Object.values(us).join(" ")).not.toMatch(/colour|aluminium|metre|litre|grey|\bcentre/i);
  });

  it("keeps the hero sentence to 12 words", () => {
    for (const m of [us, de]) expect(m.tagline.split(/\s+/).length).toBeLessThanOrEqual(12);
  });
});
