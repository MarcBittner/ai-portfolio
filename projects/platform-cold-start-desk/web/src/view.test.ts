import { expect, test } from "vitest";
import type { Answer, Picture, Plan } from "./api";
import { bars, clock, lostToRetries, note, pick, span, ticks } from "./view";

const step = (from: number, up: number | null, to: number | null) => ({ phase: "image", from, up, to, on: ["a/r"], rule: "image", why: "", line: 1 });

test("a bar is waiting, the gap until the next try, then starting", () => {
  expect(bars({ ready: 95, steps: [step(0, 40, 70)] }, 120)).toEqual([
    { kind: "wait", from: 0, to: 40 }, { kind: "gap", from: 40, to: 70 }, { kind: "start", from: 70, to: 95 }]);
  expect(bars({ ready: null, steps: [step(0, 10, 10), step(10, null, null)] }, 120)).toEqual([
    { kind: "wait", from: 0, to: 10 }, { kind: "never", from: 10, to: 120 }]);
  expect(bars({ ready: 40, steps: [] }, 120)).toEqual([{ kind: "start", from: 0, to: 40 }]);
});

test("the axis ends on a tick after the last start", () => {
  const p: Picture = { a: { ready: 401, steps: [] }, b: { ready: null, steps: [] } };
  expect(span(p)).toBe(420);
  expect(ticks(420)).toEqual([0, 60, 120, 180, 240, 300, 360, 420]);
  expect(clock(401)).toBe("6:41");
});

test("time lost to retries is the largest sum on one service", () => {
  expect(lostToRetries({ a: { ready: 1, steps: [step(0, 40, 70), step(70, 80, 85)] }, b: { ready: 1, steps: [step(0, 5, 10)] } })).toBe(35);
});

const crew = { ok: true, who: { x: "A" }, held: ["New region"], paused: [], cost: 0, why_not: "" };
const plan = { fixes: [{ gives_up: "A check." }], days: 1, minutes: 6.7, in_time: true, staff: crew, slowest: "a", loops: 0 } as unknown as Plan;
const answer = { workloads: [1, 2, 3], back_now: 1, loops_now: 1 } as unknown as Answer;

test("the note says what is true for the plan it is given", () => {
  const good = note(answer, plan);
  expect(good).toContain("1 of our 3");
  expect(good).toContain("New region waits until then");
  expect(good).toContain("- A check.");
  expect(note(answer, { ...plan, loops: 1 })).toContain("do not solve this yet");
  expect(note(answer, { ...plan, staff: { ...crew, ok: false, why_not: "Nobody knows it." } })).toContain("cannot staff this in one week: Nobody knows it.");
  const free = { ...answer, loops_now: 0, minutes_now: 1 }, none = { ...plan, fixes: [] };
  expect(note(free, none)).toContain("all 3 platform services come back by themselves, by our files in about 1 minute.");
  expect(note({ ...free, workloads: [1] } as unknown as Answer, none)).toContain("our one platform service comes back by itself");
});

test("a change is added to what is chosen now, once, and the wide one replaces the narrow ones", () => {
  expect(pick(["direct|q|"], "exempt|h|a")).toEqual(["direct|q|", "exempt|h|a"]);
  expect(pick(["exempt|h|a"], "exempt|h|a")).toEqual(["exempt|h|a"]);
  expect(pick(["exempt|h|a", "exempt|other|a"], "ignore|h|")).toEqual(["exempt|other|a", "ignore|h|"]);
});
