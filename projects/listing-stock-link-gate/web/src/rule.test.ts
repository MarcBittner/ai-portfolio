import { describe, expect, it } from "vitest";
import type { Listing, Sku } from "./checks";
import { makeAudit, SKUS } from "./sample";
import { advise, decide, killAt, measure, upperBound, worth, type Rule, type Team } from "./rule";

const sku: Sku = { id: "A", family: "Soap", words: ["soap"], variant: "Cedar", variantWords: ["cedar"], name: "Soap Cedar", barcode: "1", grams: 100, price: 7, onHand: 50 };
const sister: Sku = { ...sku, id: "B", variant: "Citrus", variantWords: ["citrus"], name: "Soap Citrus", barcode: "2" };
const skus = [sku, sister];
const l = (id: string, title: string, grams: number | null, sold: number, truth: Record<string, number>): Listing =>
  ({ id, channel: "Web", title, barcode: "1", grams, price: 7, sold, truth });
/* Right, a hidden 3 pack (2 units short a sale, 5 sales), a sister scent (one too many of A, one of B too few, 4 sales), no weight. */
const audit = [l("1", "Soap Cedar", 110, 9, { A: 1 }), l("2", "Soap Cedar", 320, 5, { A: 3 }), l("3", "Soap Citrus", 110, 4, { B: 1 }),
  l("4", "Soap Cedar", null, 2, { A: 1 })];
const rule = (on: string[], missing: Rule["missing"] = "person"): Rule => ({ on: on as Rule["on"], missing });
const team: Team = { limit: 1, perDay: 300, minutes: 3, hours: 6 };

describe("the rule on listings whose content is known", () => {
  it("barcode alone links everything: 2 wrong, 5 x 2 + 4 x 2 = 18 units wrong", () => {
    expect(measure(audit, skus, rule([]))).toMatchObject({ total: 4, alone: 4, wrong: 2, units: 18 });
  });
  it("each check catches its own kind", () => {
    expect(measure(audit, skus, rule(["weight"]))).toMatchObject({ alone: 2, wrong: 1, units: 8 });
    expect(measure(audit, skus, rule(["weight", "variant"]))).toMatchObject({ alone: 1, wrong: 0, units: 0 });
  });
  it("letting missing data pass gives work back and takes risk on", () => {
    expect(measure(audit, skus, rule(["weight", "variant"], "pass"))).toMatchObject({ alone: 2, wrong: 0 });
  });
  it("says which check stopped a listing", () => {
    expect(decide(audit[1], skus, rule(["weight", "variant"]))).toMatchObject({ alone: false, because: ["weight"] });
    expect(decide({ ...audit[0], barcode: "", title: "Garden hose" }, skus, rule([]))).toMatchObject({ alone: false, recipe: null });
  });
});

describe("how sure the sample makes us", () => {
  it("0 wrong of 300 still allows 1%, the rule of three", () => {
    expect(upperBound(0, 300)).toBeCloseTo(0.00994, 4);
    expect(upperBound(0, 0)).toBe(1);
    expect(upperBound(5, 5)).toBe(1);
  });
  it("1 wrong of 500 allows 0.95%, from the exact binomial", () => expect(upperBound(1, 500)).toBeCloseTo(0.00945, 4));
  it("day 7: at a true 1%, 5 or more wrong of 200 happens 5.2% of the time and 6 or more 1.6%", () => expect(killAt(200, 0.01)).toBe(6));
});

describe("the advice", () => {
  const m = { total: 800, alone: 600, wrong: 0, units: 0 };
  it.each([
    [{ ...m, wrong: 30 }, team, "off"],
    [{ ...m, alone: 200 }, { ...team, hours: 99 }, "unproven"],
    [m, { ...team, hours: 3 }, "overload"],
    [m, team, "on"],
    [{ ...m, alone: 0 }, team, "useless"],
  ])("%#", (measured, t, code) => expect(advise(measured, t).code).toBe(code));
  it("a quarter of 300 listings at 3 minutes is 3.75 hours", () => expect(advise(m, team).hours).toBeCloseTo(3.75));
  it("asks for the 200 links on the day the rule has made them, not before", () => {
    expect(advise(m, team).day).toBe(7);
    /* 10 listings a day, 600 of 800 linked: 7.5 links a day, so 200 links take 26.7 days */
    expect(advise(m, { ...team, perDay: 10 }).day).toBe(27);
  });
  it("says how many more clean checks would prove it: 299 for 1%", () =>
    expect(advise({ ...m, alone: 200 }, team).more).toBe(99));
});

describe("the sample shows the trade-off the page is about", () => {
  const checked = makeAudit(), at = (on: Rule["on"]) => advise(measure(checked, SKUS, rule(on)), team).code;
  it("barcode alone fails, weight alone fails, two checks are not proven, three pass, four are too much work", () => {
    expect(at([])).toBe("off");
    expect(at(["weight"])).toBe("off");
    expect(at(["weight", "variant"])).toBe("unproven");
    expect(at(["weight", "count", "variant"])).toBe("on");
    expect(at(["weight", "count", "variant", "price"])).toBe("overload");
  });
  it("has the figures the README names", () => {
    expect(measure(checked, SKUS, rule([]))).toEqual({ total: 800, alone: 677, wrong: 101, units: 3447 });
    expect(measure(checked, SKUS, rule(["weight", "count", "variant"]))).toMatchObject({ alone: 514, wrong: 0 });
    expect(worth(checked, SKUS, rule(["weight", "count", "variant"]), "price")).toEqual({ stops: 0, sends: 67 });
  });
});
