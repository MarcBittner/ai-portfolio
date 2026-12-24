import { describe, expect, it } from "vitest";
import { storeBrief } from "./brief";
import { findFixes, repair } from "./fixes";
import { makePlan, money, type Ask } from "./plan";
import { SAMPLE } from "./sample";
import { STANDARDS } from "./standards";
import { TINY } from "./fixture";
import { paidHours } from "./week";

const ask: Ask = { hours: 7, acceptPerHour: 0, maxSharePct: 50, daysAhead: 30, flatFrom: "opening" };
const plan = (stores = [TINY], more: Partial<Ask> = {}) => makePlan(stores, STANDARDS, { ...ask, ...more });

describe("giving hours back", () => {
  it("takes the hour a store can spare and leaves the count alone", () => {
    // Pre-opening work is 10 half hours: 2 to open, 4 to count, 4 of online orders that may also run later.
    const row = plan().stores[0];
    expect(row.plan.hours).toBe(7);
    expect(row.plan.week.skippedCounts).toBe(0);
    expect(money(row, row.plan)).toMatchObject({ wages: 140, loss: 0, net: 140 });
    expect(paidHours(row.plan.shifts)).toBe(210 - 7);
  });

  it("shows what a flat cut from the opening breaks", () => {
    // 21 hours are one hour a day off each of the three openers. From 09:00 half a count fits, so none does.
    const row = plan([TINY], { hours: 21 }).stores[0];
    expect(row.flat.hours).toBe(21);
    expect(row.flat.week.skippedCounts).toBe(7);
    expect(row.plan.week.skippedCounts).toBe(0);
  });

  it("gives nothing while the routine is broken", () => {
    const row = plan([{ ...TINY, unitsOnHand: 9000 }]).stores[0];
    expect(row).toMatchObject({ verdict: "fix", stop: "fix" });
    expect(row.plan.hours).toBe(0);
  });

  it("counts change pay inside the notice period", () => {
    // Half of $20 is still owed, so an hour costs $10. It is taken once $10 is accepted.
    const store = { ...TINY, noticeDays: 14 };
    const now = plan([store], { daysAhead: 13 }).stores[0];
    expect(now).toMatchObject({ verdict: "none", stop: "price" });
    expect(now.next!.perHour).toBeCloseTo(10);
    expect(plan([store], { daysAhead: 14 }).planHours).toBe(7);
    const paid = plan([store], { daysAhead: 13, acceptPerHour: 10 }).stores[0];
    expect(money(paid, paid.plan)).toMatchObject({ wages: 140, changePay: 70, net: 70 });
  });

  it("stops at the limit for one store and never goes past the ask", () => {
    expect(plan([TINY], { maxSharePct: 2 }).planHours).toBe(4); // 2% of 210 hours is 4.2
    expect(plan([TINY], { maxSharePct: 2 }).stores[0].stop).toBe("cap");
    expect(plan([TINY], { hours: 3 }).planHours).toBe(3);
    expect(plan([TINY], { hours: 0 }).planHours).toBe(0);
    expect(plan([]).planHours).toBe(0);
  });

  it("offers a reader, not hours, when the reader is what is missing", () => {
    const store = { ...TINY, unitsOnHand: 9000 };
    const fixes = findFixes(store, STANDARDS, 30);
    expect(fixes[0]).toMatchObject({ kind: "reader", fits: true, hours: 0 });
    // 72 orders x 7 points x 0.9% x $62 = $281.23 won back, less $35 for the reader.
    expect(fixes[0].net).toBeCloseTo(246.232, 3);
    expect(fixes.some((f) => f.kind === "add")).toBe(false);
    expect(plan([fixes[0].store]).planHours).toBe(7);
  });

  it("tells the store what is not expected of it when a loss was accepted", () => {
    const row = plan([TINY], { hours: 60, acceptPerHour: 500 }).stores[0];
    expect(row.plan.week.skippedCounts).toBeGreaterThan(0);
    expect(row.plan.week.hardShort).toBe(0);
    expect(storeBrief(row)).toContain("not planned  RFID count, 0 h of 2 h. The rest is not expected of you this week");
  });

  it("puts applied fixes and the full roster into the store brief", () => {
    const text = storeBrief(plan().stores[0], ["One more reader"]);
    expect(text).toContain("Decided for this store:\n  One more reader");
    expect(text).toMatch(/Mon:\n  On shift: \d from 0\d:00 to 1\d:30/);
  });

  it("never makes a sample store worse, and repairs the broken ones", () => {
    const p = makePlan(SAMPLE, STANDARDS, { ...ask, hours: 120, maxSharePct: 6, daysAhead: 10 });
    for (const r of p.stores) {
      expect(r.plan.week.loss.total).toBeLessThanOrEqual(r.base.loss.total + 0.01);
      expect(r.plan.week.hardShort).toBeLessThanOrEqual(r.base.hardShort);
    }
    expect(p.planHours).toBe(105);
    for (const r of p.stores.filter((x) => x.verdict === "fix")) expect(repair(r.store, STANDARDS, 10).fits, r.store.name).toBe(true);
  });
});
