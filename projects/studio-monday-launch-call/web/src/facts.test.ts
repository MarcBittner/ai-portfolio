import { expect, test } from "vitest";
import { factsFor, hasNews } from "./facts.ts";
import { read } from "./parse.ts";
import { asFiled, find, outcome, steps } from "./plan.ts";
import { SAMPLE } from "./sample.ts";
import { callList, overall, rate } from "./words.ts";

const s = read(SAMPLE).studio!;
const job = (name: string) => s.jobs.find((j) => j.name === name)!;

test("a client hears the promised date, not that the work could be ready sooner", () => {
  const { plan, outcome: o } = find(s);
  const f = factsFor(s, plan, o, job("Larkmoor Grocers"), {});
  expect(o.runs["Larkmoor Grocers"].launch).toBe("2027-01-21");
  expect(f).toMatchObject({ decision: "holds", launch: "2027-02-08", held: [{ name: "Complaints", passed: 70, bar: 90, cases: 40 }] });
  expect(f.others).toContain("Corvane Motors");
  expect(hasNews(f)).toBe(true);
});

test("a stuck launch gets no date, and says which part holds it up", () => {
  const plan = asFiled(s);
  const f = factsFor(s, plan, outcome(s, plan), job("Tessaly Skincare"), {});
  expect(f).toMatchObject({ decision: "none", launch: null, waiting: [{ name: "Skin claims", passed: 93 }] });
});

test("a movable date that moves is given as moved", () => {
  const { plan, outcome: o } = find(s);
  expect(factsFor(s, plan, o, job("Osterfield Sport"), {})).toMatchObject({ decision: "moves", launch: "2027-03-15" });
  expect(hasNews(factsFor(s, plan, o, job("Wrenholt Hotels"), {}))).toBe(false);
});

test("a rate just under its bar is not rounded up to it", () => {
  expect(rate(359, 400)).toBe(89);
  expect(rate(29, 100)).toBe(29);
});

test("a good overall rate can hide the stuck part", () => {
  // 194 + 150 + 73 + 28 of 200 + 160 + 80 + 40
  expect(overall(job("Larkmoor Grocers"))).toBe(92);
});

test("the call list carries each step, its price and every date", () => {
  const found = find(s);
  const text = callList(s, found.plan, found.outcome, steps(s, found));
  expect(text).toContain("Larkmoor Grocers: launch without Complaints ($48,000)");
  expect(text).toContain("Osterfield Sport: promised 12 Mar, forecast 15 Mar");
  expect(text).toContain("Cost of the plan: $63,000");
});
