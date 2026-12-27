import { expect, test } from "vitest";
import { BadLog, draw, readLog, WORKLOADS } from "./traffic";

const log = (n: number, row = (i: number) => `${100 + i * 0.5},${1000 + i},${50}`) =>
  "arrival_s,prompt_tokens,output_tokens\n" + Array.from({ length: n }, (_, i) => row(i)).join("\n");

test("a drawn trace repeats, and its means are what was asked for", () => {
  const w = WORKLOADS[2], a = draw(w, 4000, 3);
  expect(a).toEqual(draw(w, 4000, 3));
  const mean = (f: (r: (typeof a)[0]) => number) => a.reduce((s, r) => s + f(r), 0) / a.length;
  expect(mean((r) => r.prompt) / w.prompt).toBeCloseTo(1, 0);
  expect(mean((r) => r.output) / w.output).toBeCloseTo(1, 0);
  expect(mean((r) => r.cached / r.prompt)).toBeCloseTo(0.9, 1);
  expect(a[3999].at / 4000).toBeCloseTo(1, 1);
});

test("a log keeps its gaps and is brought to one request a second", () => {
  const { requests, rate } = readLog(log(101));
  expect(rate).toBeCloseTo(2);
  expect(requests[0].at).toBe(0);
  expect(requests[100].at).toBeCloseTo(100);
});

test.each([
  ["", "empty"],
  ["a,b\n1,2", "no column arrival_s"],
  [log(10), "At least 50"],
  [log(60, () => "5,10,10"), "same second"],
  [log(60, (i) => (i === 3 ? "x,1,1" : `${i},1,1`)), 'Line 5: arrival_s is "x"'],
  [log(60, (i) => (i === 3 ? "3,0,1" : `${i},1,1`)), "Line 5: prompt_tokens is 0"],
  [log(60, (i) => `${i},1.5,1`), "whole number"],
  [log(5001), "more than 5000"],
])("a bad log says what is wrong", (text, says) => {
  expect(() => readLog(text)).toThrow(BadLog);
  expect(() => readLog(text)).toThrow(says);
});
