import { expect, test } from "vitest";
import type { Result, Segment, Work } from "./types";
import { change, readable, runsOutAt, scaleFrom, span } from "./view";

const seg = (minutes: number, runs: boolean): Segment =>
  ({ from: "", to: "", status: "", runs, provider_runs: runs, stopped: false, minutes, kind: "" });

test("the target mark skips stopped time", () => {
  // 60 run, 100 stopped, 240 run: a target of 120 falls 220 minutes into the 400 on the strip.
  expect(runsOutAt([seg(60, true), seg(100, false), seg(240, true)], 120)).toBe(55);
  expect(runsOutAt([seg(60, true), seg(100, false)], 60)).toBeNull();
});

test("time reads in hours and minutes", () => {
  expect([span(45), span(480), span(520)]).toEqual(["45 min", "8 h", "8 h 40 min"]);
});

test("the scale leaves room under the lowest value", () => {
  expect([scaleFrom([85, 89.5]), scaleFrom([85, 2])]).toEqual([80, 0]);
});

test("a decision is told with its consequence", () => {
  const at = (result: string, rate: number, credit: number, pay_now: number) => ({
    tickets: [{ ticket: "4230", resolution: { result }, response: { result: "met" } }],
    decision: { rate, credit, pay_now, headline: "Send notice" },
  }) as unknown as Result;
  expect(change(at("missed", 89.5, 1640.7, 100), at("met", 90.2, 820.35, 920.35))).toBe(
    "Ticket 4230 is now met. Service level 89.5% to 90.2%. Service credit $1,640.70 to $820.35. Pay now $100.00 to $920.35.");
  expect(change(at("met", 90, 1, 1), at("met", 90, 1, 1))).toBe("Recalculated. The advice did not change.");
});

test("a contract file with parts missing is not drawn", () => {
  const review = { period: "2026-11" }, contract = { support_start: "08:00", support_end: "18:00", history: [], credit_tiers: [], targets: {} };
  const ok = (x: unknown) => readable(x as Work);
  expect(ok({ contract, review })).toBe(true);
  for (const bad of [{}, 5, null, { ...contract, history: [null] }, { ...contract, targets: { P1: null } }]) expect(ok({ contract: bad, review })).toBe(false);
  expect(ok({ contract, review: 5 })).toBe(false);
});
