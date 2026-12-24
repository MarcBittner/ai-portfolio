import { describe, expect, it } from "vitest";
import type { Case, Review } from "./types";
import { change, headline, mark, paid, quiet, readSaved, solved, start, summary, undo } from "./view";

const tally = { agent: "A", runs: 5, reported: 1, valid: 4, low: 1, high: 3 };
const base: Review = {
  decision: "hold", findings: [], cases: [], agents: [], solve: { ...tally, runs: 10 }, reversal: null,
  verdicts: { right: 5, wrong_pass: 2, open: 2, void: 1 }, checks: {},
};
const run = (more: Partial<Case>): Case => ({
  id: "run-01", kind: "run", label: "run-01", agent: "A", steps: [], answer: null, reward: 1, passed: true, results: {},
  truth: "pass", basis: "", verdict: "right", ruled: false, lines: [], ...more,
});

describe("what the first screen says", () => {
  it("puts a reversed ranking before the count of wrong rewards", () => {
    expect(headline({ ...base, reversal: { grader: "B", checked: "A" } })).toContain("ranks B first");
    expect(headline(base)).toBe("2 of 10 rewards are wrong.");
    expect(headline({ ...base, verdicts: { right: 9, open: 1 } })).toBe("1 run needs your ruling.");
  });
  it("shows a range while rulings are open", () => {
    expect(solved(tally)).toEqual({ rate: "25 to 75%", count: "1 to 3 of 4" });
    expect(solved({ ...tally, low: 3 })).toEqual({ rate: "75%", count: "3 of 4" });
    expect(paid(tally).rate).toBe("20%");
    expect(solved({ ...tally, valid: 0, low: 0, high: 0 }).rate).toBe("none");
  });
  it("leaves out what did not happen", () => {
    expect(summary(base)).toBe(
      "10 recorded runs: 5 scored right, 2 paid for wrong work, 2 waiting for your ruling, 1 not counted because the environment failed.");
  });
});

describe("marks", () => {
  it("flags any reward for doing nothing, even below the pass mark", () => {
    expect(mark(run({ id: "probe:idle", kind: "probe", passed: false, reward: 0.1 })).tone).toBe("bad");
    expect(mark(run({ id: "probe:idle", kind: "probe", passed: false, reward: 0 })).text).toBe("Rightly refused");
  });
  it("folds only probes that behave", () => {
    expect(quiet(run({ id: "probe:skip:1:x", kind: "probe", passed: false }))).toBe(true);
    expect(quiet(run({ id: "probe:skip:1:x", kind: "probe", verdict: "wrong_pass" }))).toBe(false);
    expect(quiet(run({}))).toBe(false);
  });
});

describe("saved work", () => {
  const work = start({ spec: { title: "t", prompt: "p", checks: [], pass_at: 1 }, recorded: "abc", yaml: "" }, "one");
  it("undoes one step at a time", () => {
    const a = change(work, { rulings: { r1: "pass" } });
    const b = change(a, { rulings: { r1: "fail" } });
    expect(undo(b).rulings).toEqual({ r1: "pass" });
    expect(undo(undo(b)).rulings).toEqual({});
    expect(undo(work)).toBe(work);
  });
  it("counts a second quick click on the same button once", () => {
    const a = change(work, { rulings: { r1: "pass" } });
    expect(change(a, { rulings: { r1: "pass" } })).toBe(a);
  });
  it("survives a round trip and ignores rubbish", () => {
    expect(readSaved(JSON.stringify({ one: work, two: { spec: 1 }, three: null }))).toEqual({ one: work });
    expect(readSaved("{nope")).toEqual({});
    expect(readSaved(null)).toEqual({});
  });
});
