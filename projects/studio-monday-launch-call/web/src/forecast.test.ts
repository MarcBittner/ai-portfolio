import { expect, test } from "vitest";
import { forecast, lowest } from "./forecast.ts";
import type { Part } from "./types.ts";

const part = (bar: number, cases: number, ...passed: number[]): Part => ({
  key: "J / P", name: "P", bar, outputs: 0, minutes: 0, share: 0, ways: [],
  rounds: passed.map((p, i) => ({ round: i + 1, passed: p, cases })),
});

test("failures that halve each round: 10% to 3% takes two more rounds", () => {
  // ln(0.03 / 0.10) / ln(0.5) = 1.74, so the second round gets there
  const f = forecast(part(97, 100, 60, 80, 90), 5);
  expect(f).toMatchObject({ rounds: 2, stuck: false, why: "pace" });
  expect(f.keep).toBeCloseTo(0.5);
});

test("a part at its bar needs no round", () => {
  expect(forecast(part(90, 50, 30, 45), 5)).toMatchObject({ rounds: 0, stuck: false, why: "met" });
});

test("a part that barely moves is stuck, whoever works on it", () => {
  // failures 14, 12, 12 of 40: x0.926 a round, so 10% is 14.3 rounds away
  expect(forecast(part(90, 40, 26, 28, 28), 5)).toMatchObject({ rounds: null, stuck: true, why: "flat" });
});

test("a part that gets worse is stuck", () => {
  expect(forecast(part(90, 40, 30, 32, 29), 5)).toMatchObject({ rounds: null, stuck: true, why: "worse" });
});

test("only the last two steps set the pace, so an old jump does not hide a flat line", () => {
  expect(forecast(part(90, 100, 10, 70, 71, 71), 5).stuck).toBe(true);
});

test("six rounds away is slow, seven is stuck", () => {
  // failures x0.8 a round from 32%: 6 rounds reach 8.4%, 7 rounds reach 6.7%
  expect(forecast(part(91, 100, 50, 60, 68), 5)).toMatchObject({ rounds: 6, stuck: false });
  expect(forecast(part(93, 100, 50, 60, 68), 5)).toMatchObject({ rounds: null, stuck: true });
});

test("with one test round or none, the team's estimate is used and named as such", () => {
  expect(forecast(part(90, 40, 20), 4)).toMatchObject({ rounds: 4, why: "estimate" });
  expect(forecast(part(90, 40), 4)).toMatchObject({ rounds: 4, why: "estimate" });
});

test("the reader's own number replaces the forecast", () => {
  expect(forecast(part(90, 40, 26, 28, 28), 5, 2)).toMatchObject({ rounds: 2, stuck: false, why: "yours" });
});

test("30 of 30 passed can still be a part that fails one case in twelve", () => {
  // Wilson one-sided 95%: n / (n + 1.6449^2) = 30 / 32.706
  expect(lowest(30, 30)).toBeCloseTo(91.7, 1);
});
