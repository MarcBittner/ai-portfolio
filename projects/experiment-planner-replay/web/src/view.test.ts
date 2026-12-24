import { describe, expect, it } from "vitest";
import type { Card, Now, Opened, Plan, Score } from "./types";
import { compare, day, headline, limitText, list, madeBy, planLabel, player, rangeText, ticks, verdict } from "./view";

const score = (title: string, agents: number[], optimizer: number[]): Score =>
  ({ id: title, title, team: 9, chance: 5, weeks: { agents, optimizer }, leaked: 2, papers: 2, refuted: 0 });

describe("score", () => {
  it("compares start by start", () => {
    // Differences 2, 4: mean 3, standard deviation 1.414, standard error 1.
    expect(compare(score("A", [3, 3], [5, 7]))).toEqual({ gain: 3, clear: true });
    // Differences 0, 4: mean 2, standard error 2.
    expect(compare(score("A", [3, 3], [3, 7]))).toEqual({ gain: 2, clear: false });
    expect(compare(score("A", [3, 3], [3, 3])).clear).toBe(false);
  });
  it("names where the agents help and where they do not", () => {
    const up = score("A", [3, 3], [5, 5]), down = score("B", [5, 5], [3, 3]), even = score("C", [3, 4], [4, 3]);
    expect(verdict([up, down, even])).toBe("Neither planner wins everywhere. The agents save weeks in A. They cost weeks in B.");
    expect(verdict([even])).toBe("No clear difference between the two planners.");
    expect(verdict([down])).toContain("The optimizer alone is ahead.");
  });
});

it("asks no question about a target that nobody reached", () => {
  const o = { card: { target: 40, result_name: "efficiency" }, team: { reached: null, line: [] } } as unknown as Opened;
  expect(headline(o, { reached: null } as Now, null, true)).toContain("Lower the target");
});
it("tells what has just happened", () => {
  const o = { card: { target: 28, result_name: "efficiency", names: {} }, team: { reached: 11, line: [] }, chance: 5.4 } as unknown as Opened;
  const now = (line: (number | null)[], reached: number | null = null) => ({ line, reached, left: 9 }) as Now;
  const plan = (...codes: string[]) => ({ week: 3, picks: [1, 2], claims: codes.map((code) => ({ code, factor: "Soak", low: 1, high: 2, verdict: code === "SUPPORTED" ? "keep" : "drop" })) }) as unknown as Plan;
  expect(headline(o, now([24]), null, true)).toContain("needed 11 weeks to reach 28%");
  expect(headline(o, now([24, 26]), null, true)).toBe("Week 2 raised the best result from 24% to 26%. The target is 28%.");
  expect(headline(o, now([24, 24]), null, true)).toBe("Week 2 brought nothing better than 24%.");
  expect(headline(o, now([null, null]), null, true)).toBe("Week 2 gave no run within the limits yet.");
  expect(headline(o, now([24]), plan("AGAINST_OUR_DATA", "AGAINST_OUR_DATA"), true)).toBe("Our own runs speak against 2 claims, so they are dropped. The optimizer picks week 3 alone.");
  expect(headline(o, now([24]), plan("SUPPORTED", "NOT_KNOWN_YET"), true)).toBe("A claim is dropped. One claim steers the 2 runs of week 3: Soak 1 to 2.");
  expect(headline(o, now([24, 29], 2), null, false)).toContain("does not count");
  expect(headline(o, now([29], 1), null, true)).toContain("first week already reached 28%");
});
it("says who planned a whole replay, not only its last week", () => {
  const plan = (proposer: string, trouble = "", you = false) =>
    ({ who: { proposer, reviewer: proposer, model: "m", trouble }, claims: you ? [{ by: "you", verdict: "keep" }] : [] }) as unknown as Plan;
  expect(player(madeBy([], plan("rules")), true)).toBe("Agents, by rule");
  expect(player(madeBy([], plan("model")), true)).toBe("Agents, with m");
  expect(player(madeBy(madeBy([], plan("rules", "late")), plan("model")), true)).toBe("Agents, partly with m");
  expect(player(madeBy(madeBy([], plan("rules", "", true)), plan("rules")), true)).toBe("Agents, by rule, with your changes");
  expect(player(["rules"], false)).toContain("final report");
});
it("speaks of heat only in the samples", () => {
  expect(limitText({ id: "front", kept: 90 } as Card)).toContain("90% of it left after heat");
  expect(limitText({ id: "own", kept: 0.5 } as Card)).toBe(", and kept of at least 0.5");
});
it("writes ranges, days, lists and scales", () => {
  // The README names these two buttons.
  expect([planLabel(2), planLabel(3)]).toEqual(["Plan week 2", "Plan week 3"]);
  expect(rangeText({ w: "Sputter power, W" }, { factor: "w", low: 50, high: 80 })).toBe("Sputter power 50 to 80 W");
  expect(rangeText({}, { factor: "w", low: 2, high: 2 })).toBe("w 2");
  expect(rangeText({ w: "Oxygen, %" }, { factor: "w", low: 1, high: 2 })).toBe("Oxygen 1 to 2%");
  expect(day("2026-01-05")).toBe("5 Jan 2026");
  expect(list(["a", "b", "c"])).toBe("a, b and c");
  expect(ticks(23.5, 28.7)).toEqual([24, 26, 28]);
  expect(ticks(1, 1)).toEqual([1]);
});
