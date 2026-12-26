import { expect, test } from "vitest";
import type { Part, State } from "./types";
import { conclusion, fromField, isOwn, mark, paysFrom, pct, reads, usd } from "./view";

test("the quoted words are found whatever their case or apostrophe", () => {
  expect(mark("Can’t do it For That. Sorry", "for that")).toEqual(["Can’t do it ", "For That", ". Sorry"]);
  expect(mark("no", "not there")).toEqual(["no", "", ""]);
  expect(mark("no", "")).toEqual(["no", "", ""]);
});

test("numbers read as a person would say them", () => {
  expect([usd(2650), usd(-12.4), usd(-0.3), pct(0.004), pct(0.996), pct(0.354)]).toEqual(["$2,650", "-$12", "$0", "under 1%", "over 99%", "35%"]);
  expect([fromField("09:05"), fromField("")]).toEqual([545, null]);
  expect(reads("ask", 2750)).toBe("Wants $2,750");
});

test("the conclusion groups parts by verdict and leaves the whole desk out", () => {
  const part = (key: Part["key"], verdict: string, gain: number): Part =>
    ({ key, verdict, blend: { gain, error: 1 }, by_day: [], upkeep: 3, pays_from: null });
  expect(conclusion([part("whole", "Keep it", 33), part("rate_named", "Keep it", 37), part("reason", "Drop it", 2), part("day_check", "No proof", 1)]))
    .toBe("Keep reading the rate a carrier names ($37 a load). Drop reading why a carrier said no ($2 a load). No proof yet for asking if today is an ordinary day ($1 a load).");
});

test("break-even in words", () => {
  expect([paysFrom(null), paysFrom(0), paysFrom(1), paysFrom(9)]).toEqual(["At no share of broken days", "Even with no broken days", "From 1 broken day in 100", "From 9 broken days in 100"]);
});

test("a changed log or lane is the reader's own load, a changed miss cost is not", () => {
  const s = { log: "2000 yes", replies: [], load: { lane: "A to B", miles: 5, miss_cost: 1 } } as unknown as State;
  expect(isOwn(s, s)).toBe(false);
  expect(isOwn({ ...s, load: { ...s.load, miss_cost: 9 } }, s)).toBe(false);
  expect(isOwn({ ...s, log: "x" }, s)).toBe(true);
});

test("three parts with one verdict read as a list", () => {
  const part = (key: Part["key"]): Part => ({ key, verdict: "No proof", blend: { gain: 1, error: 1 }, by_day: [], upkeep: 3, pays_from: null });
  expect(conclusion([part("rate_named"), part("reason"), part("day_check")]))
    .toBe("No proof yet for reading the rate a carrier names ($1 a load), reading why a carrier said no ($1 a load) and asking if today is an ordinary day ($1 a load).");
});
