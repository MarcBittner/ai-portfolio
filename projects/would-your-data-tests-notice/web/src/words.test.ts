import { expect, it } from "vitest";
import type { Fault, Program } from "./api";
import { headline, reviewNote, signed, time } from "./words";

const fault = (id: string, state: Fault["state"], percent: number, silent = false): Fault => ({
  id, title: `Mistake ${id}`, story: "", seen: 1, state, by: [], diff: null, table: "", silent,
  effect: { totals: [{ label: "Homes", right: 10, wrong: 10, percent: 0 }, { label: "Money, $", right: 1000, wrong: 1000 + percent * 10, percent }], counties: [], more: 0, off: Math.abs(percent) },
});
const plan = { minutes: 70, gain: 1, faults: [], tests: [{ label: "unique on a.b", minutes: 10, sees: ["Mistake a"], yaml: "" }] };
const p: Program = { id: "x", name: "X", owner: "Dana", tests: 5, green: 5, red: [], noisy: [], idle: ["t"], skipped: [], tried: 1, wolf: 0, reach: 2, yearly: 2, worst: "a", plan, all: plan,
  faults: [fault("a", "missed", 50), fault("b", "warned", 5, true), fault("c", "caught", 80)] };

it("shows the total that moved most", () => expect(headline(p.faults[0]).label).toBe("Money, $"));
it("writes times and signs", () => expect([time(45), time(60), time(210), signed(-3.25), signed(1200)]).toEqual(["45 min", "1 h", "3 h 30 min", "-3.3%", "+1,200%"]));
it("writes a note with the worst mistake, the tests to add and what no test sees", () => {
  const note = reviewNote(p);
  expect(note).toContain("Dana, all 5 of your tests on X are green today, and 2 planted mistakes would still reach the client.");
  expect(note).toContain("Money would read 1,500 instead of 1,000.");
  expect(note).toContain("- unique on a.b. It notices: mistake a.");
  expect(note).toContain("No test of these kinds sees: mistake b.");
  expect(note).not.toContain("istake c");
});
it("says so when nothing is left", () => expect(reviewNote({ ...p, faults: [fault("c", "caught", 80)] })).toContain("Nothing to add"));
