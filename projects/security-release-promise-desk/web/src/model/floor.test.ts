import { expect, it } from "vitest";
import { advise } from "./advise";
import { readPlan } from "./intake";
import { SAMPLE } from "./sample";

// In a file of its own because it runs the longest searches, and vitest runs files side by side.
const read = readPlan(SAMPLE);
if ("errors" in read) throw new Error(read.errors.join());
const base = read.plan;
const at = (floor: number) =>
  advise({ ...base, rules: { ...base.rules, floor } }, { lend: true, swap: true, stop: true, coach: true }).options[0];

it("holds a floor of 30% by stopping work nobody was promised", () => {
  const best = at(30);
  expect(best.changes.filter((c) => c.type === "stop")).toEqual([{ type: "stop", id: "UI-31" }, { type: "stop", id: "DEV-07" }]);
  expect([best.score.belowFloor, best.score.missed]).toEqual([false, 0]);
}, 30_000);

it("keeps every promise at 35%, which takes six changes", () => {
  // 24 of 93 days are security or reliability. 35% allows 68 days, so 25 have to go. The four unpromised pieces that
  // may be stopped hold 8, 7, 6 and 7 days, 28 in all, and three of them are not enough. Two more changes save the dates.
  const best = at(35);
  expect(best.changes.flatMap((c) => (c.type === "stop" ? [c.id] : [])).sort()).toEqual(["DEV-07", "SGN-11", "UI-30", "UI-31"]);
  expect([best.score.belowFloor, best.score.missed, best.changes.length]).toEqual([false, 0, 6]);
}, 30_000);

it("breaks one promise for a floor of 40%", () => {
  // 40% allows 60 days. Without the four pieces 65 are left, so a promise has to go.
  const best = at(40);
  expect([best.score.belowFloor, best.score.fixedMissed, best.score.missed]).toEqual([false, 0, 1]);
}, 30_000);
