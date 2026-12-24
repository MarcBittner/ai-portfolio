import { describe, expect, it } from "vitest";
import { list, newProject, readWeeks, savedState, whatChanged } from "./logic";
import type { Fix, Plan, State } from "./types";

const plan = (build: string[], go: string[], hours = 1): Plan => ({
  weeks: 1, feasible: true, hours, weeks_used: 1, build, controls: [], alone: null, more: null, less: null,
  musts_cost_hours: 0,
  projects: ["A", "B", "C"].map((name) => ({
    id: name, name, hours: 1, choice: "plan", decision: go.includes(name) ? "go" : "wait", weeks: 1, fixes: [], why: "",
  })),
});
const fixes = [{ id: "g", name: "Gateway" }, { id: "q", name: "Queue" }] as Fix[];

describe("weeks typed by the reader", () => {
  it("takes whole and half weeks, and says what is wrong otherwise", () => {
    expect([readWeeks("14"), readWeeks(" 7.5 "), readWeeks("7,5"), readWeeks("0")]).toEqual([14, 7.5, 7.5, 0]);
    for (const bad of ["", "abc", "-1", "61", "0.3", "1e9"]) expect(typeof readWeeks(bad)).toBe("string");
  });
});

describe("what changed", () => {
  it("names the new build and who joined or left", () => {
    expect(whatChanged(plan(["g"], ["A", "B"]), plan(["q"], ["A", "C"]), fixes)).toBe(
      "The build changed: now Queue, not Gateway. Now goes live: C. No longer goes live: B.");
    expect(whatChanged(plan(["g"], ["A"]), plan([], ["A"]), fixes)).toBe(
      "Building once no longer pays: Gateway dropped.");
    expect(whatChanged(plan([], ["A"]), plan([], ["A"]), fixes)).toBe("The advice stays the same.");
  });
  it("joins names the way people write them", () => {
    expect([list([]), list(["A"]), list(["A", "B", "C"])]).toEqual(["", "A", "A, B and C"]);
  });
});

describe("saved work", () => {
  const sample: State = { weeks: 14, costs: { g: { build: 1, adopt: 1 } }, projects: [{ id: "1", text: "x", choice: "plan" }] };
  it("comes back when it is whole, else the sample is used", () => {
    const mine = { ...sample, weeks: 3 };
    expect(savedState(JSON.stringify(mine), sample)).toEqual(mine);
    for (const bad of [null, "", "{", "null", "{}", JSON.stringify({ ...mine, costs: {} }),
      JSON.stringify({ ...mine, weeks: 99 }), JSON.stringify({ ...mine, projects: [{ id: 1 }] })])
      expect(savedState(bad, sample)).toEqual(sample);
  });
});

it("a second new project gets its own name", () => {
  const a = newProject([]);
  expect(newProject([a])).toContain("name: New project 2\n");
  expect(newProject([a, newProject([a])])).toContain("name: New project 3\n");
});
