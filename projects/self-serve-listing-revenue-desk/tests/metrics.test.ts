import { beforeEach, describe, expect, it } from "vitest";
import { NOW, seed, Subscription } from "@/lib/data";
import { mrr, readout, retention } from "@/lib/metrics";
import { parseOrder, placeOrder, reset, snapshot } from "@/lib/store";

const sub = (o: Partial<Subscription>): Subscription => ({ id: "x", business: "b", town: "Ashford", job: "be-found", product: "featured-listing", plan: "monthly", start: 0, end: null, ...o });

describe("metrics", () => {
  it("counts MRR only for active monthly subscriptions", () => {
    expect(mrr([sub({}), sub({ end: 2 }), sub({ plan: "one-time" })], 3)).toBe(39);
  });

  it("leaves cohorts too young to know out of retention", () => {
    expect(retention([sub({ start: 0, end: 1 }), sub({ start: 0 }), sub({ start: NOW })], 1)).toBe(0.5);
  });

  it("is deterministic", () => {
    expect(seed()).toEqual(seed());
  });

  it("credits revenue only when the interval clears zero", () => {
    const { visitors } = seed();
    const announce = readout(visitors, "announce");
    expect(announce.verdict).toBe("Ship it");
    expect(announce.provenRevenue).toBeGreaterThan(0);
    const small = readout(visitors, "slow-days");
    expect(small.verdict).toBe("Not proven yet");
    expect(small.provenRevenue).toBe(0);
  });
});

describe("self-serve order", () => {
  beforeEach(reset);

  it("adds to MRR", () => {
    const before = snapshot().totals.mrr;
    const order = parseOrder({ business: "Test Cafe", town: "Ashford", job: "slow-days", plan: "monthly" });
    if (typeof order === "string") throw new Error(order);
    placeOrder(order);
    expect(snapshot().totals.mrr).toBe(before + 29);
  });

  it("refuses one-time pricing for a recurring job and unknown jobs", () => {
    expect(parseOrder({ business: "a", town: "Ashford", job: "be-found", plan: "one-time" })).toMatch(/one-off/);
    expect(parseOrder({ business: "a", town: "Ashford", job: "toString", plan: "monthly" })).toMatch(/job/);
    expect(parseOrder(null)).toMatch(/name/);
  });
});
