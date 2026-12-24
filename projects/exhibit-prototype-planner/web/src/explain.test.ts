import { describe, expect, it } from "vitest";
import { solve } from "./engine";
import { blockedReason, brief, changes, mondayList, optionNote } from "./explain";
import { parseRuns, recordResult } from "./results";
import { sampleLog, sampleProject } from "./sample";
import type { Project } from "./types";

const base = sampleProject();
const plan = solve(base);
const edit = (p: Project, name: string, lead: number): Project => ({
  ...p,
  parts: p.parts.map((x) => (x.name === name ? { ...x, unknown: { ...x.unknown!, fallback: { ...x.unknown!.fallback, lead } } } : x)),
});

describe("the sample tells the story the page promises", () => {
  it("tests three questions, and leaves two for lack of people", () => {
    expect(plan.tests.map((t) => t.part).sort()).toEqual(["Hand tracking", "Petal drive", "Voice pickup"]);
    expect(plan.onTime).toBeCloseTo(1);
    expect(plan.untested.onTime).toBeCloseTo(0.33);
    expect(blockedReason(base, plan, "Fog screen")).toContain("Nobody on the project");
    expect(optionNote(base, plan, "Visitor sensing", "test")).toContain("Voice pickup");
  });
  it("turns a slower fallback supplier into a different call, with the reason", () => {
    const slow = edit(base, "Hand tracking", 42);
    const after = solve(slow);
    expect(after.calls.get("Hand tracking")).toBe("both");
    const said = changes(base, plan, slow, after);
    expect(said[0]).toMatch(/^Hand tracking: Test first → Carry both\. A test would run until Thu 14 Jan at best, and a route closes on the morning of Wed 13 Jan/);
  });
  it("fails the sample hand tracking log and still opens on time", () => {
    const part = base.parts.find((x) => x.name === "Hand tracking")!;
    const after = recordResult(base, part.name, parseRuns(sampleLog(part)!).runs, plan);
    expect(after.parts.find((x) => x.name === part.name)!.settled).toBe("fails");
    const next = solve(after);
    expect(next.onTime).toBeCloseTo(1);
    const said = changes(base, plan, after, next);
    expect(said[0]).toContain("103 of 120 runs");
    expect(said[0]).toContain("“Touch foil under a glass top” can start Fri 15 Jan and has to start by Mon 25 Jan");
    expect(said).toContain("The project still opens on time in 100% of cases.");
  });
  it("shows what one more pair of hands is worth", () => {
    const lead = plan.hires.find((h) => h.person === "Freelance projection lead")!;
    expect(lead.saving).toBeGreaterThan(5_000);
    expect(lead.tests).toContain("Fog screen");
  });
});

it("lists the next ten working days in date order and puts them in the brief", () => {
  const list = mondayList(base, plan);
  expect(list.map((x) => x.day)).toEqual(list.map((x) => x.day).sort((a, b) => a - b));
  const text = brief(base, plan);
  for (const item of list) expect(text).toContain(item.text);
  expect(text).toContain("Fog screen");
});
