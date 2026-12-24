import { expect, test } from "vitest";
import { axisStart, firstToOpen, money, place, readNumber, setCall } from "./logic";
import type { Bet, BetResult, Review } from "./types";

test("money", () => {
  expect(money(2_300_000)).toBe("$2.3M");
  expect(money(999_600)).toBe("$1.0M");
  expect(money(-262_000)).toBe("-$262K");
  expect(money(-0.2)).toBe("$0");
});

test("a number field keeps out what is not a number in range", () => {
  expect(readNumber("1,200", 0, 5000)).toBe(1200);
  for (const bad of ["", "  ", "abc", "-1", "6000", "Infinity"]) expect(readNumber(bad, 0, 5000)).toBeNull();
  expect(readNumber("1.5", 0, 5, true)).toBeNull();
});

test("the scale holds every mark", () => {
  const bets = [{ bar: 80, claimed: 91 }] as Bet[];
  expect(axisStart(bets, [{ cases: 10, low: 0.588 }] as BetResult[])).toBe(50);
  expect(axisStart(bets, [{ cases: 0, low: 0 }] as BetResult[])).toBe(50);
  expect(place(75, 50)).toBe(50);
  expect(place(20, 50)).toBe(0);
});

test("the first bet to open is the stop with the thinnest log", () => {
  const r = (id: string, advice: string, cases: number) => ({ id, advice, cases }) as BetResult;
  expect(firstToOpen([r("a", "go", 5), r("b", "stop", 90), r("c", "stop", 25)])).toBe("c");
  expect(firstToOpen([r("a", "go", 5)])).toBe("a");
  expect(firstToOpen([])).toBeNull();
});

test("a call can be set and taken back without touching the old review", () => {
  const q = { calls: {} } as Review;
  const set = setCall(q, "a", "continue");
  expect(set.calls).toEqual({ a: "continue" });
  expect(setCall(set, "a", null).calls).toEqual({});
  expect(q.calls).toEqual({});
});
