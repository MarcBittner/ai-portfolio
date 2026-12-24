import { expect, test } from "vitest";
import { launch, quarter, team } from "./fixtures";
import { problem, run } from "./plan";
import type { Launch, Move, Quarter } from "./types";

const none = { science: 0, clinical: 0, privacy: 0, regulatory: 0 };
const week = (q: Quarter, id = "a", moves: Move[] = []) => run(q, moves).rows.find((r) => r.id === id)!.finish;

// 4 engineer-weeks / 2 engineers = weeks 1-2, science 10h = week 3, clinical 20h = 4-5, regulatory 5h = 6, release 7-8.
test("one launch, worked by hand", () => {
  const q = quarter({ launches: [launch({ healthWeeks: 2, ordinaryWeeks: 2, review: { science: 10, clinical: 20, privacy: 0, regulatory: 5 } })] });
  const r = run(q, []).rows[0];
  expect(r.finish).toBe(8);
  expect(r.cells.map((c) => c.step).join(" ")).toBe("build build science clinical clinical regulatory release release");
});

// Both reach Clinical in week 2. A takes weeks 2-3, B waits those two and takes week 4, release 5-6.
const queue = (engineersB = 4) => quarter({
  teams: [team({ id: "t", engineers: 4 }), team({ id: "u", engineers: engineersB }), team({ id: "spare", engineers: 6 })],
  launches: [
    launch({ id: "a", healthWeeks: 4, review: { ...none, clinical: 20 } }),
    launch({ id: "b", team: "u", healthWeeks: 4, review: { ...none, clinical: 10 } }),
  ],
});

test("a launch behind another at a review desk waits, and the wait names the desk and the blocker", () => {
  const b = run(queue(), []).rows[1];
  expect(b.finish).toBe(6);
  expect(b.waits).toEqual([{ on: "clinical", weeks: 2, behind: ["a"] }]);
});

test("more engineers do not move a launch that waits for Clinical", () => {
  expect(week(queue(3), "b")).toBe(6);
  expect(week(queue(3), "b", [{ kind: "people", from: "spare", to: "u", count: 2 }])).toBe(6);
});

test("first in the queue swaps who waits", () => {
  const m: Move[] = [{ kind: "first", launch: "b" }];
  expect(week(queue(), "b", m)).toBe(4);
  expect(week(queue(), "a", m)).toBe(6);
});

test("stopping the blocker frees the desk", () => {
  expect(week(queue(), "b", [{ kind: "stop", launch: "a" }])).toBe(4);
  expect(week(queue(), "a", [{ kind: "stop", launch: "a" }])).toBeNull();
});

test("hours a launch leaves over in a week go to the next in line", () => {
  const q = queue();
  q.launches[0].review.clinical = 5;
  q.launches[1].review.clinical = 5;
  expect([week(q, "a"), week(q, "b")]).toEqual([4, 4]);
});

// 8 engineer-weeks: 4 a week at most even with 8 free engineers, so 2 weeks build + 2 release.
test("no more than four engineers fit on one launch", () => {
  expect(week(quarter({ teams: [team({ engineers: 8 })], launches: [launch({ healthWeeks: 8 })] }))).toBe(4);
});

// Two movers start in week 3: 2+2 in weeks 1-2, then 4 a week. 12 weeks of work: 4 done, 8 left = 2 more weeks.
test("people who move give nothing for two weeks", () => {
  const q = quarter({ teams: [team({ engineers: 2 }), team({ id: "u", engineers: 4 })], launches: [launch({ healthWeeks: 12 })] });
  expect(week(q)).toBe(8);
  expect(week(q, "a", [{ kind: "people", from: "u", to: "t", count: 2 }])).toBe(6);
});

test("live support comes off a team before launches", () => {
  expect(week(quarter({ teams: [team({ engineers: 4, live: 2 })], launches: [launch({ healthWeeks: 4 })] }))).toBe(4);
});

// Agents finish 15 where 10 were finished: 6 ordinary weeks become 4. Health logic stays 4. (4+4)/2 = 4 weeks + 2.
test("agents speed up ordinary code only", () => {
  const q = quarter({ teams: [team({ finishedWith: 15 })], launches: [launch({ healthWeeks: 4, ordinaryWeeks: 6 })] });
  expect(week(q)).toBe(7);
  expect(week(q, "a", [{ kind: "agents", team: "t" }])).toBe(6);
});

test("agents are refused when more changes failed in the pilot, and the plan ignores the move", () => {
  const q = quarter({ teams: [team({ finishedWith: 15, failedBefore: 4, failedWith: 9 })], launches: [launch({ ordinaryWeeks: 6 })] });
  const m: Move = { kind: "agents", team: "t" };
  expect(problem(q, [], m)).toMatch(/4%.*9%/);
  expect(week(q, "a", [m])).toBe(week(q));
  expect(run(q, [m]).refused).toHaveLength(1);
});

test("a team cannot fall under its smallest safe size", () => {
  const q = quarter({ teams: [team(), team({ id: "u", engineers: 5, smallest: 4 })] });
  expect(problem(q, [], { kind: "people", from: "u", to: "t", count: 2 })).toMatch(/smallest/);
  expect(problem(q, [], { kind: "people", from: "u", to: "t", count: 1 })).toBe("");
});

test("a team takes one change a quarter", () => {
  const q = quarter({ teams: [team({ finishedWith: 15 }), team({ id: "u", engineers: 9 })] });
  const m: Move = { kind: "people", from: "u", to: "t", count: 1 };
  expect(problem(q, [{ kind: "agents", team: "t" }], m)).toMatch(/one change/);
});

test("medical wording adds the submission and the agency wait; the narrower wording takes both away", () => {
  const q = quarter({ launches: [launch({ healthWeeks: 2, review: { ...none, regulatory: 10 }, claim: "Detects perimenopause", narrowClaim: "Shows your temperature over time" })] });
  // build 1, regulatory 10+60h = weeks 2-8, agency 20 weeks = 9-28, release 29-30.
  expect(week(q)).toBe(30);
  // build 1, regulatory 2, release 3-4.
  expect(week(q, "a", [{ kind: "narrow", launch: "a" }])).toBe(4);
});

test("a ruling by Regulatory beats the reading of the words, both ways", () => {
  const q = quarter({ launches: [launch({ claim: "Shows your temperature", ruling: "medical" })] });
  expect(week(q)).toBeGreaterThan(20);
  q.launches[0] = launch({ claim: "Detects perimenopause", ruling: "wellness" });
  expect(week(q)).toBe(2);
});

test("a narrower wording that is itself medical is refused", () => {
  const q = quarter({ launches: [launch({ claim: "Detects PCOS", narrowClaim: "Screens for PCOS" })] });
  expect(problem(q, [], { kind: "narrow", launch: "a" })).toMatch(/still/);
});

// Shared work: build 1, no release because no member sees it. Dependent builds in week 2, release 3-4.
test("a launch waits for the shared work it needs, and never ships when that is stopped", () => {
  const q = quarter({
    teams: [team({ engineers: 4 }), team({ id: "p", engineers: 4 })],
    launches: [launch({ id: "s", team: "p", reach: 0, healthWeeks: 4 }), launch({ id: "a", healthWeeks: 4, needs: "s" })],
  });
  expect(week(q, "s")).toBe(1);
  expect(week(q)).toBe(4);
  const stopped = run(q, [{ kind: "stop", launch: "s" }]).rows[1];
  expect(stopped.finish).toBeNull();
  expect(stopped.why).toMatch(/needs s/);
});

test("overrun stretches build work", () => {
  expect(week(quarter({ overrun: 50, launches: [launch({ healthWeeks: 4 })] }))).toBe(5);
});

test("only launches inside the quarter count for members helped", () => {
  const q = quarter({ weeks: 7, launches: [launch({ id: "a", healthWeeks: 8 }), launch({ id: "b", healthWeeks: 8 })] });
  // a: weeks 1-4 +2 = 6. b: weeks 5-8 +2 = 10. Each 1000 x 10 points x half = 50.
  const r = run(q, []);
  expect(r.rows.map((x) => x.finish)).toEqual([6, 10]);
  expect(r.helped).toBe(50);
  expect(r.shipped).toBe(1);
});

test("a desk with no hours never finishes instead of looping", () => {
  const q = quarter({ hours: { science: 0, clinical: 0, privacy: 0, regulatory: 0 }, launches: [launch({ review: { ...none, clinical: 1 } })] });
  expect(week(q)).toBeNull();
});
