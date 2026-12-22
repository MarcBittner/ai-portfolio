import { describe, expect, it } from "vitest";
import { buildAudience, buildReport, parseCampaign, type Outcome } from "../src/domain.js";
import type { CampaignInput, Candidate } from "../src/types.js";

const input: CampaignInput = { category: "Bath", minScore: 25, discountPct: 20, budgetUsd: 1000, holdoutPct: 0, channels: ["email", "app"] };
const person = (shopperId: number, over: Partial<Candidate> = {}): Candidate => ({
  shopperId, name: "Test P.", score: 60, topProduct: "Waffle robe", priceUsd: 100, optedIn: ["email"], daysSincePurchase: null, ...over,
});

describe("audience", () => {
  it("leaves out low intent, recent buyers and shoppers not opted in", () => {
    const { members, forecast } = buildAudience(
      [person(1), person(2, { score: 10 }), person(3, { daysSincePurchase: 3 }), person(4, { optedIn: ["publisher"] }), person(5, { optedIn: ["app", "email"] })],
      input,
    );
    expect(members.map((m) => [m.shopperId, m.channel])).toEqual([[1, "email"], [5, "email"]]);
    expect(forecast.excluded).toEqual({ belowScore: 1, boughtRecently: 1, noChannel: 1, overBudget: 0 });
  });

  it("stops at the discount budget, strongest intent first", () => {
    const { members, forecast } = buildAudience(Array.from({ length: 40 }, (_, i) => person(i + 1, { score: 100 - i })), { ...input, budgetUsd: 50 });
    expect(forecast.expectedDiscountUsd).toBeLessThanOrEqual(50);
    expect(forecast.excluded.overBudget).toBeGreaterThan(0);
    expect(members[0]!.score).toBe(100);
  });

  it("rejects settings outside their range", () => {
    expect(() => parseCampaign({ ...input, discountPct: 90 })).toThrow("discountPct");
    expect(() => parseCampaign({ ...input, channels: [] })).toThrow("channel");
    expect(() => parseCampaign({ ...input, minScore: Number.NaN })).toThrow("minScore");
  });
});

describe("report", () => {
  const rows = (arm: Outcome["arm"], shoppers: number, buyers: number, discountUsd = 0): Outcome[] =>
    Array.from({ length: shoppers }, (_, i) => ({ arm, channel: "email" as const, revenueUsd: i < buyers ? 100 : null, discountUsd: i < buyers ? discountUsd : 0 }));

  it("counts only what the offer added over the holdout", () => {
    const r = buildReport([...rows("offer", 80, 20, 10), ...rows("holdout", 20, 2)]);
    expect([r.extraOrders, r.extraRevenueUsd, r.discountUsd, r.costPerExtraOrderUsd]).toEqual([12, 1200, 200, 16.67]);
  });

  it("claims nothing without a usable holdout", () => {
    expect(buildReport(rows("offer", 50, 20)).verdict).toContain("too small");
  });
});
