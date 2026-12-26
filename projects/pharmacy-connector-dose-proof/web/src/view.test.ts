import { describe, expect, it } from "vitest";
import type { Config, Order, Proof, Run } from "./api";
import { afterPrinting, answered, headline, readingWords, sorted } from "./view";

const order = (rx: string, status: string, ratio: number | null): Order => ({ rx, drug: "X", said: "", would: "30 x 3 mg", made: "30 x 6 mg", ratio, status, why: "50% too weak" });

describe("view", () => {
  it("puts the most dangerous order first, too weak counts like too strong", () => {
    const o = sorted([order("1", "same", 1), order("2", "wrong", 1.4), order("3", "wrong", 0.5), order("4", "wrong", 1000), order("5", "unexplained", 1.1)]);
    expect(o.map((x) => x.rx)).toEqual(["4", "3", "2", "5", "1"]);
  });
  it("names the worst order in the headline", () => {
    const h = headline({ verdict: "stop", wrong: 2, compared: 9, worst: order("77", "wrong", 0.5) } as Proof);
    expect(h.text).toContain("2 of 9 past orders");
    expect(h.text).toContain("order 77");
  });
  it("sends a wrong column back to the columns, not to the pharmacist", () => {
    const p = { verdict: "stop", lost: true, wrong: 0, compared: 42, rules: [{ options: [{ fits: 2 }, { fits: 5 }] }] } as unknown as Proof;
    expect(headline(p).text).toContain("only 5 of the 42 past orders");
  });
  it("says what became of an order that was set aside", () => {
    const p = { verdict: "go", same: 41, compared: 42, orders: [order("1", "set aside", 1.5)] } as unknown as Proof;
    expect(headline(p).text).toContain("1 order was explained by the pharmacist and set aside");
  });
  it("an answer moves the rule and leaves the old rules alone", () => {
    const rules = { unit: "mg", strength: "tablet", qty: "tablets", basis: {} };
    expect(answered(rules, { "basis:ketotifen": "base", strength: "dose" })).toEqual({ unit: "mg", strength: "dose", qty: "tablets", basis: { ketotifen: "base" } });
    expect(rules).toEqual({ unit: "mg", strength: "tablet", qty: "tablets", basis: {} });
  });
  it("remembers printed orders", () => {
    const c = afterPrinting({ reading: [], standing: [], known: { a: null } } as Config, { print: [{ rx: "b", job: { label_mg: 2, tablets: 30 } }] } as unknown as Run);
    expect(c.known).toEqual({ a: null, b: [2, 30] });
  });
  it("says a reading in words", () => {
    expect(readingWords(["mg", "dose", "tablets"])).toBe("strength is one dose, split over its tablets; quantity is tablets; a blank unit is mg");
  });
});
