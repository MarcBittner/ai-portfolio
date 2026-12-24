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

it("breaks one promise for a floor of 35%", () => {
  const best = at(35);
  expect([best.score.belowFloor, best.score.fixedMissed, best.score.missed]).toEqual([false, 0, 1]);
}, 30_000);
