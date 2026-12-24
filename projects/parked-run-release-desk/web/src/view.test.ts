import { describe, expect, it } from "vitest";
import type { Finding, Run } from "./types";
import { missingFields, place, readFiles, span, ticks, title, toggle, windowFor } from "./view";

const run = (started: string, ends: string | null) => ({ started, ends }) as Run;
const finding = (more: Partial<Finding>) => ({ runs: [], newRuns: [], state: "S", ...more }) as Finding;

describe("the run chart", () => {
  it("covers every run and puts the window where it belongs", () => {
    const view = span([run("2026-01-01T00:00:00Z", "2026-01-11T00:00:00Z")], "2026-01-06T00:00:00Z");
    expect(place(Date.parse("2026-01-06T00:00:00Z"), view)).toBe(50);
    expect(ticks(view).length).toBeLessThanOrEqual(8);
  });
  it("does not let a run with a year to go squeeze the rest", () => {
    const view = span([run("2026-01-01T00:00:00Z", "2027-01-01T00:00:00Z")], "2026-01-02T00:00:00Z");
    expect((view.to - view.from) / 86_400_000).toBe(31);
  });
});

describe("ways out", () => {
  it("adds, changes and takes back a choice, and keeps the order", () => {
    const one = toggle([], "a", "keep");
    const two = toggle(one, "b", "allow");
    expect(toggle(two, "a", "wait")).toEqual([{ finding: "a", option: "wait" }, { finding: "b", option: "allow" }]);
    expect(toggle(two, "a", "keep")).toEqual([{ finding: "b", option: "allow" }]);
  });
  it("names the role and the function with its alias", () => {
    const said = title(finding({ kind: "denied", target: "r:plan-step:next", newRuns: ["m"] }));
    expect(said).toBe("Role r does not let new m runs call plan-step:next");
  });
});

it("finds the missing fields", () => {
  expect(missingFields({ required: ["job", "market"] }, { job: "x" })).toEqual(["market"]);
  expect(missingFields("lambda:InvokeFunction", "arn")).toEqual([]);
});

it("does not send a window that lies before the export of the files", () => {
  expect(windowFor('{"exportedAt":"2027-02-01T00:00:00Z"}', "2026-12-17T18:00:00Z")).toBeNull();
  expect(windowFor('{"exportedAt":"2026-12-17T09:00:00Z"}', "2026-12-17T18:00:00Z")).toBe("2026-12-17T18:00:00Z");
  expect(windowFor("{", "2026-12-17T18:00:00Z")).toBe("2026-12-17T18:00:00Z");
});

it("says which file is broken", () => {
  expect(() => readFiles({ plan: "{}", contracts: "{", runs: "{}" })).toThrow(/^contracts:/);
  expect(() => readFiles({ plan: "[]", contracts: "{}", runs: "{}" })).toThrow(/^plan:/);
});
