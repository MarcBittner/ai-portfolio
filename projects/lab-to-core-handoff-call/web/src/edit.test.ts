import { describe, expect, it } from "vitest";
import { addRun, freeId, remember, mergeFix, mergeWaiting, planFix, recordCheck, ruleOf, setMust } from "./edit";
import type { Capability, Workspace } from "./types";

const c: Capability = {
  id: "x", name: "X", about: "", demand: { yearly: 1, basis: "guess", source: "" },
  commits: [{ id: "a1", on: "2027-01-01", by: "Ana", summary: "", files: ["src/x"] }],
  criteria: [{ id: "K", text: "k", area: "", platforms: ["Windows"], sessions: 10, watches: ["src/"], must: true, supportHours: 3 }],
  runs: [{ id: "R1", name: "r", criteria: ["K"], platforms: ["Windows"], sessions: 10, commit: "a1", on: "2027-01-01", pass: true, result: "", testBy: "agent-1" }],
  checks: [
    { id: "run", name: "Run it", criteria: ["K"], platforms: ["Windows"], sessions: 10, hours: 1, lab: null, labDays: 0, kind: "run" },
    { id: "read", name: "Read it", criteria: ["K"], platforms: ["Windows"], sessions: 0, hours: 1, lab: null, labDays: 0, kind: "review" }],
  fixes: [{ id: "f", name: "Mend", criteria: ["K"], hours: 2, touches: ["src/x"] }],
  waiting: [{ id: "w1", on: "2027-01-02", by: "agent-1", summary: "", files: ["src/x"] }],
};

describe("edits", () => {
  it("merges a waiting change once, also when pressed twice", () => {
    const once = mergeWaiting(c, "w1");
    expect(once.commits.map((m) => m.id)).toEqual(["a1", "w1"]);
    expect(mergeWaiting(once, "w1")).toBe(once);
  });
  it("lands a fix as a commit that names the criterion", () => {
    const after = mergeFix(c, "f", "2027-01-04");
    expect(after.commits[1]).toMatchObject({ id: "fix-f", summary: "Mend (fixes K)", files: ["src/x"] });
    expect(after.fixes).toEqual([]);
  });
  it("records a check on the newest build", () => {
    const after = recordCheck(mergeWaiting(c, "w1"), "run", false, "2027-01-05");
    expect(after.runs[1]).toMatchObject({ id: "R2", commit: "w1", pass: false, testBy: "you", sessions: 10 });
  });
  it("turns a read test into a reviewed run, and a rejected one into none", () => {
    expect(recordCheck(c, "read", true, "").runs[0].reviewedBy).toBe("you");
    expect(recordCheck(c, "read", false, "").runs).toEqual([]);
  });
  it("does not let a read test on one platform approve another platform's test", () => {
    const two = { ...c, runs: [...c.runs, { ...c.runs[0], id: "R2", platforms: ["macOS"] }] };
    expect(recordCheck(two, "read", true, "").runs.map((r) => r.reviewedBy)).toEqual(["you", undefined]);
    expect(recordCheck(two, "read", false, "").runs.map((r) => r.id)).toEqual(["R2"]);
  });
  it("lets a person read a test that only another agent has read", () => {
    expect(recordCheck({ ...c, runs: [{ ...c.runs[0], reviewedBy: "agent-9" }] }, "read", true, "").runs[0].reviewedBy).toBe("you");
  });
  it("takes back a typed number as one step", () => {
    const w = (hoursPerDay: number) => ({ hoursPerDay }) as Workspace;
    const typed = remember(remember([], { w: w(14), what: "Hours" }, true), { w: w(1), what: "Hours" }, true);
    expect(typed.map((s) => s.w.hoursPerDay)).toEqual([14]);
    expect(remember(typed, { w: w(16), what: "Hours" }, false)).toHaveLength(2);
  });
  it("sets and reads the rule for a criterion", () => {
    for (const rule of ["must", "carry", "cheaper"]) expect(ruleOf(setMust(c, "K", rule).criteria[0])).toBe(rule);
  });
  it("never reuses an id", () => {
    expect(freeId("a", ["a", "a-2"])).toBe("a-3");
    expect(planFix(planFix(c, "K", 1, []), "K", 1, []).fixes.map((f) => f.id)).toEqual(["f", "fix-K", "fix-K-2"]);
    expect(addRun({ ...c, runs: [{ ...c.runs[0], id: "R2" }] }, c.runs[0]).runs[1].id).toBe("R2-2");
  });
});
