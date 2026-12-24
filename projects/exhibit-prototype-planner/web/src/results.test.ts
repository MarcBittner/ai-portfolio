import { describe, expect, it } from "vitest";
import { parseDay } from "./calendar";
import { countBack, solve } from "./engine";
import { judge, parseRuns, recordResult, waitsFor } from "./results";
import type { Part, PassLine, Project } from "./types";

const line: PassLine = { atMost: true, limit: 90, unit: "ms", share: 95, runsPerDay: 20 };
const runs = (good: number, bad: number) => [...Array(good).fill(80), ...Array(bad).fill(120)];

describe("reading a bench log", () => {
  it("takes the last column, skips a header and counts a lost run as a miss", () => {
    const log = parseRuns("run,latency_ms\n1,84\n2,timeout\n3,91.5\n");
    expect(log).toEqual({ runs: [84, null, 91.5], errors: [] });
    expect(judge([84, null, 91.5], line).inside).toBe(1);
  });
  it("reads one line of numbers as many runs", () => {
    expect(parseRuns("84 91 77").runs).toEqual([84, 91, 77]);
  });
  it("names the line it cannot read, and never guesses at a decimal comma", () => {
    expect(parseRuns("84\nabout 90\n77").errors).toEqual(["Line 2: “about 90” is neither a reading nor a lost run."]);
    expect(parseRuns("84,5\n77,1").errors).toHaveLength(2);
    expect(parseRuns("  \n").errors).toHaveLength(1);
  });
});

describe("pass, fail or not settled", () => {
  it("wants 45 clean runs before it believes 95 in 100", () => {
    // 0.95^44 = 0.1047 and 0.95^45 = 0.0994, against a 10 percent chance of being fooled.
    expect(judge(runs(44, 0), line)).toMatchObject({ verdict: "open", needed: 1 });
    expect(judge(runs(45, 0), line).verdict).toBe("works");
  });
  it("asks for more clean runs after one miss", () => {
    // With one miss, 0.95^n + n x 0.05 x 0.95^(n-1) first drops to 0.10 at n = 77.
    expect(judge(runs(39, 1), line)).toMatchObject({ verdict: "open", needed: 37 });
  });
  it("fails when a part that good would almost never do so badly", () => {
    // Five or more misses in 40 happen 4.8 percent of the time at 95 in 100; four or more, 13.8 percent.
    expect(judge(runs(35, 5), line).verdict).toBe("fails");
    expect(judge(runs(36, 4), line).verdict).toBe("open");
  });
  it("never drops an idea on a handful of runs", () => {
    // One miss in one run happens 5 percent of the time at 95 in 100, but one dropped reading is not a test.
    expect(judge([null], line).verdict).toBe("open");
    expect(judge(runs(0, 9), line).verdict).toBe("open");
    expect(judge(runs(0, 10), line).verdict).toBe("fails");
  });
  it("copes with a huge, hopeless log", () => {
    const t = performance.now();
    expect(judge(runs(10_000, 10_000), line).verdict).toBe("fails");
    expect(performance.now() - t).toBeLessThan(1_000);
  });
  it("turns round for a floor", () => {
    expect(judge(Array(45).fill(100), { ...line, atMost: false }).verdict).toBe("works");
    expect(judge(Array(45).fill(80), { ...line, atMost: false }).verdict).toBe("fails");
  });
});

const d = (day: string) => parseDay(`2027-${day}`)!;
const eye = (name: string): Part => ({
  name, exhibit: "Wall", needs: [], drawn: { label: "Camera", lead: 0, work: 8, cost: 10_000 },
  unknown: {
    question: "?", odds: 60, fallback: { label: "Buttons", lead: 7, work: 2, cost: 6_000 }, ideaValue: 20_000,
    skill: "vision", testDays: 2, testLead: 0, testCost: 500, pass: line,
  },
});
const project = (parts: Part[]): Project => ({
  name: "P", today: d("01-04"), opening: d("02-01"), slipPerDay: 5_000, budget: 0, holidays: [],
  parts: [...parts, { name: "Install", exhibit: "Site", needs: parts.map((x) => x.name), drawn: { label: "Fit", lead: 0, work: 5, cost: 0 } }],
  people: [{ name: "Dev", skills: ["vision"], rate: 500, from: d("01-04"), until: d("12-31"), onProject: true }],
});

describe("a result changes the plan", () => {
  it("books the days and the money, and sends a failure to the fallback", () => {
    const before = project([eye("Eye")]);
    const after = recordResult(before, "Eye", runs(35, 5), solve(before));
    expect(after.parts[0]).toMatchObject({ settled: "fails", notBefore: d("01-06"), spent: 1_500 });
    expect(after.people[0].from).toBe(d("01-06"));
    expect(solve(after)).toMatchObject({ onTime: 1, cash: 7_500 });
    expect(before.parts[0].settled).toBeUndefined();
  });
  it("adds up logs while the question stays open, and asks only for the days still needed", () => {
    const before = project([eye("Eye")]);
    const more = recordResult(before, "Eye", runs(39, 1), solve(before));
    // 37 more clean runs at 20 a day are two days.
    expect(more.parts[0]).toMatchObject({ tally: { inside: 39, total: 40 }, unknown: { testDays: 2, testCost: 0 } });
    const done = recordResult(more, "Eye", runs(37, 0), solve(more));
    expect(done.parts[0].settled).toBe("works");
    expect(done.parts[0].spent).toBe(2_500);
  });
  it("gives up on the test when the runs still needed do not fit before the last day", () => {
    const before = project([eye("Eye")]);
    const slow = { ...before, parts: before.parts.map((x) => (x.unknown ? { ...x, unknown: { ...x.unknown, pass: { ...line, runsPerDay: 5 } } } : x)) };
    const after = recordResult(slow, "Eye", runs(39, 1), solve(slow));
    // Eight more days from 6 January end on the 15th; both routes are open until the 13th.
    const plan = solve(after);
    expect(plan.options.get("Eye")!.test.blocked).toBe("late");
    expect(plan.calls.get("Eye")).not.toBe("test");
  });
  it("wants results in the order one person runs the tests", () => {
    const p = project([eye("Eye"), eye("Ear")]);
    const plan = solve(p);
    expect(plan.tests).toHaveLength(2);
    expect(waitsFor(plan, plan.tests[0].part)).toBeNull();
    expect(waitsFor(plan, plan.tests[1].part)).toBe(plan.tests[0].part);
  });
});

it("shows the steps behind a last day", () => {
  const steps = countBack(project([eye("Eye")]), "Eye");
  expect(steps.map((s) => [s.part, s.start, s.end])).toEqual([
    ["Eye", d("01-13"), d("01-25")],
    ["Install", d("01-25"), d("02-01")],
  ]);
});
