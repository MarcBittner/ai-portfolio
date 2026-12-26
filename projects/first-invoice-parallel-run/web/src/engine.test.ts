import { describe, expect, it } from "vitest";
import { price, type Contract, type Rules, STANDARD, type UsageEvent } from "./engine";

const S = [{ upTo: 50_000, price: 1_200_000 }, { upTo: 200_000, price: 950_000 }, { upTo: null, price: 800_000 }];
const contract = (over: Partial<Contract> = {}): Contract =>
  ({ account: "A", start: "2026-01-01", fee: 0, discount: 0, minimum: 0, tiers: S, ...over });
const event = (used: string, units: number, id = used, received = used): UsageEvent =>
  ({ id, account: "A", used: Date.parse(used), received: Date.parse(received), units });
const total = (c: Contract, events: UsageEvent[], rules: Partial<Rules> = {}, month = "2026-11") =>
  price(c, events, month, { ...STANDARD, ...rules })?.total;

describe("one invoice, worked out by hand", () => {
  it("prices 120,000 units in bands or all at the band reached", () => {
    const use = [event("2026-11-05T12:00:00Z", 120_000)];
    expect(total(contract(), use, { tiers: "graduated" })).toBe(12650); // 50 x 1.20 + 70 x 0.95
    expect(total(contract(), use, { tiers: "volume" })).toBe(11400); // 120 x 0.95
  });

  it("puts exactly 50,000 units in the first band", () => {
    expect(total(contract(), [event("2026-11-05T12:00:00Z", 50_000)], { tiers: "volume" })).toBe(6000);
  });

  it("rounds 1,500 + 400 on one day and 90 on the next four ways", () => {
    const use = [event("2026-11-05T09:00:00Z", 1500), event("2026-11-05T15:00:00Z", 400), event("2026-11-06T09:00:00Z", 90)];
    expect(total(contract(), use, { round: "none" })).toBe(239); // 1.990 x 1.20 = 2.388
    expect(total(contract(), use, { round: "event" })).toBe(480); // 2 + 1 + 1
    expect(total(contract(), use, { round: "day" })).toBe(360); // 2 + 1
    expect(total(contract(), use, { round: "month" })).toBe(240); // 2
  });

  it("splits a first month that starts on 13 October", () => {
    const c = contract({ start: "2026-10-13", fee: 24000 }); // 19 days
    expect(total(c, [], { fee: "actual" }, "2026-10")).toBe(14710); // 240 x 19 / 31
    expect(total(c, [], { fee: "thirty" }, "2026-10")).toBe(15200); // 240 x 19 / 30
    expect(total(c, [], { fee: "full" }, "2026-10")).toBe(24000);
    expect(total(c, [], { fee: "actual" }, "2026-11")).toBe(24000);
    expect(total(c, [], {}, "2026-09")).toBeUndefined();
  });

  it("never charges more than one fee on a 30-day basis", () => {
    expect(total(contract({ start: "2026-10-01", fee: 24000 }), [], { fee: "thirty" }, "2026-10")).toBe(24000);
  });

  it("closes the month at local midnight, on both sides of the clock change", () => {
    const zone = "America/New_York";
    expect(total(contract(), [event("2026-12-01T03:30:00Z", 10_000)], { zone })).toBe(1200); // 22:30 on 30 November
    expect(total(contract(), [event("2026-12-01T03:30:00Z", 10_000)], { zone: "UTC" })).toBe(0);
    expect(total(contract(), [event("2026-11-01T04:30:00Z", 10_000)], { zone })).toBe(1200); // 00:30, still summer time
    expect(total(contract(), [event("2026-11-01T03:30:00Z", 10_000)], { zone })).toBe(0); // 23:30 on 31 October
  });

  it("counts late use by the day it was used or received", () => {
    const late = [event("2026-11-30T10:00:00Z", 10_000, "x", "2026-12-02T10:00:00Z")];
    expect(total(contract(), late, { clock: "used" })).toBe(1200);
    expect(total(contract(), late, { clock: "received" })).toBe(0);
  });

  it("counts a retry once or every time", () => {
    const twice = [event("2026-11-05T09:00:00Z", 10_000, "x"), event("2026-11-05T09:00:00Z", 10_000, "x", "2026-11-05T09:02:00Z")];
    expect(total(contract(), twice, { copies: "once" })).toBe(1200);
    expect(total(contract(), twice, { copies: "each" })).toBe(2400);
  });

  it("compares the minimum before or after the discount", () => {
    const c = contract({ discount: 2000, minimum: 12000 });
    const use = [event("2026-11-05T12:00:00Z", 100_000)];
    // 100 x 0.95 = 95.00
    expect(total(c, use, { tiers: "volume", minimum: "before" })).toBe(9600); // 120 less 20%
    expect(total(c, use, { tiers: "volume", minimum: "after" })).toBe(12000); // 76 raised to 120
  });

  it("takes the discount off usage only, or off the fee too", () => {
    const c = contract({ discount: 1000, fee: 30000 });
    const use = [event("2026-11-05T12:00:00Z", 10_000)];
    expect(total(c, use, { discount: "usage" })).toBe(31080); // 300 + 10.80
    expect(total(c, use, { discount: "all" })).toBe(28080); // 270 + 10.80
  });
});
