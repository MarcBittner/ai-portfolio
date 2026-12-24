import { describe, expect, it } from "vitest";
import { STANDARDS } from "./standards";
import { onShift, paidHours, reasonFor, runWeek, sellingCover } from "./week";
import { crew, TINY } from "./fixture";
import type { Store } from "./types";

describe("a store week", () => {
  it("pays shifts without the meal and never sends everyone to eat at once", () => {
    expect(paidHours([{ day: 0, start: 16, end: 37, people: 3 }])).toBe(30);
    expect(paidHours([{ day: 0, start: 16, end: 24, people: 1 }])).toBe(4);
    const on = onShift(TINY.shifts, 0, sellingCover(TINY, STANDARDS, 0));
    expect(Math.min(...on.slice(16, 37))).toBe(2);
  });

  it("asks for one associate per 16 visitors an hour, and never fewer than two", () => {
    // Monday is 0.8 of 200 visitors. The weights over 16 half hours are 3 x 0.5, 4 x 1, 6 x 1.4 and 3 x 0.8 = 16.3.
    // Peak half hour: 160 x 1.4 / 16.3 = 13.7 visitors, at 8 per associate: 2 people. At 400 visitors: 27.5, so 4.
    const at = (visitors: number) => sellingCover({ ...TINY, visitors }, STANDARDS, 0);
    expect(at(200)[28]).toBe(2);
    expect(at(400)[28]).toBe(4);
    expect(at(400)[19]).toBe(0);
  });

  it("costs nothing when every count is finished before opening", () => {
    const week = runWeek(TINY, STANDARDS, TINY.shifts);
    expect(week.brokenDays).toEqual([]);
    expect(week.loss.total).toBe(0);
    expect(week.accuracy).toEqual([100, 100, 100, 100, 100, 100, 100]);
  });

  it("loses every count when the crew starts half an hour later, and prices the short ships", () => {
    // Three half hours are left for a count of four. No count all week: 7 points down every day.
    // 72 orders a week x 7 points x 0.9% = 4.536 short ships, at $62 = $281.23.
    const week = runWeek(TINY, STANDARDS, crew(17, 37, 3));
    expect(week.skippedCounts).toBe(7);
    expect(week.accuracy[2]).toBe(93);
    expect(week.shortOrders).toBeCloseTo(4.536, 6);
    expect(week.loss.total).toBeCloseTo(281.232, 3);
  });

  it("lets accuracy drift between counts and carries Sunday into Monday", () => {
    // Counted on Tuesday only. Points lost Mon to Sun: 6 0 1 2 3 4 5.
    // Orders: 13 x 6 + 10 x 1 + 10 x 2 + 10 x 3 + 9 x 4 + 9 x 5 = 219 order points x 0.9% = 1.971.
    const store = { ...TINY, countDays: [false, true, false, false, false, false, false] };
    const week = runWeek(store, STANDARDS, store.shifts);
    expect(week.accuracy).toEqual([94, 100, 99, 98, 97, 96, 95]);
    expect(week.shortOrders).toBeCloseTo(1.971, 6);
  });

  it("does not let stock drift on a day the store is closed", () => {
    const store = { ...TINY, sunday: null, countDays: [false, false, false, false, false, true, false], shifts: crew(16, 37, 3, [0, 1, 2, 3, 4, 5]) };
    expect(runWeek(store, STANDARDS, store.shifts).accuracy[0]).toBe(99);
  });

  it("names the limit that stops a job", () => {
    const why = (store: Store) => {
      const count = runWeek(store, STANDARDS, store.shifts).days[0].tasks.find((t) => t.id === "count")!;
      expect(count.placed).toBe(0);
      return reasonFor(store, STANDARDS, 0, store.shifts, count);
    };
    expect(why({ ...TINY, unitsOnHand: 9000 })).toBe("reader");
    // From 09:30 three people have one half hour: a second reader does not save a two-hour count, an 08:00 start does.
    expect(why({ ...TINY, shifts: crew(19, 38, 3) })).toBe("people");
    expect(why({ ...TINY, unitsOnHand: 9000, shifts: crew(19, 38, 3) })).toBe("both");
    expect(why({ ...TINY, unitsOnHand: 30000 })).toBe("window");
  });

  it("says so when either a reader or more people would do", () => {
    // Refill of 300 units x 0.8 (Monday) x 60% x 0.8 minutes = 115 minutes, 4 half hours, by 11:00. The count holds it until 10:00,
    // when one of three people is free: 2 of 4. Unlimited people allow three at once from 10:00. Two readers end the count at 09:00.
    const store = { ...TINY, unitsSold: 300, onlineOrders: 0 };
    const refill = runWeek(store, STANDARDS, store.shifts).days[0].tasks.find((t) => t.id === "refillAm")!;
    expect(refill.placed).toBe(2);
    expect(reasonFor(store, STANDARDS, 0, store.shifts, refill)).toBe("either");
  });

  it("treats a floor with too few people as a fault, whatever it costs", () => {
    // One person all day against a cover of two: 16 half hours open, plus the one the meal takes.
    expect(runWeek(TINY, STANDARDS, crew(16, 37, 1)).days[0].coverShort).toBe(17);
  });
});
