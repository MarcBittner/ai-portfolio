import { expect, test } from "vitest";
import { bestPlan } from "./advise";
import { parseTrial, toCsv } from "./csv";
import { DEFAULTS, evaluate, NO_REPAIR, type Student } from "./engine";
import { noteFor } from "./note";
import { sampleTrial } from "./sample";

const rows = sampleTrial();
const status = (r: ReturnType<typeof evaluate>) => Object.fromEntries(r.claims.map((c) => [c.id, c.status]));

test("the sample opens with a real loss: too many schools gone and a coin-toss study", () => {
  const r = evaluate(rows, DEFAULTS, NO_REPAIR);
  expect([r.schools.lostTool, r.schools.tool, r.schools.lostComparison, r.schools.comparison]).toEqual([4, 22, 1, 22]);
  expect(r.rating).toBe("limited");
  expect(r.power).toBeLessThan(0.6);
  expect(r.planned.power).toBeGreaterThan(0.8);
});

test("the tempting fix raises power, looks fine on the attrition count, and loses every claim", () => {
  const now = evaluate(rows, DEFAULTS, NO_REPAIR);
  const r = evaluate(rows, DEFAULTS, { ...NO_REPAIR, lowUse: "drop", chatbotSchools: "drop" });
  expect(r.power).toBeGreaterThan(now.power + 0.1);
  expect(r.cost).toBe(0);
  expect(r.rating).toBe("fails");
  expect(Object.values(status(r))).toEqual(["lost", "lost", "lost", "lost"]);
});

test("the best plan brings the main claim back, stays in budget and never leaves schools out", () => {
  const b = bestPlan(rows, DEFAULTS);
  expect(b.result.cost).toBeLessThanOrEqual(DEFAULTS.budget);
  expect(b.plan.lowUse).not.toBe("drop");
  expect(b.plan.chatbotSchools).toBe("keep");
  expect(status(b.result).main).toBe("stands");
  expect(b.result.rating).toBe("full");
});

test("each thing bought is needed: take one away and a claim gets weaker", () => {
  const b = bestPlan(rows, DEFAULTS);
  expect(b.items.length).toBeGreaterThan(1);
  for (const item of b.items) expect(item.loss).toMatch(/drops|falls/);
});

test("the advice changes with the boundary, the budget and nothing to spend", () => {
  const strict = bestPlan(rows, DEFAULTS).plan;
  const loose = bestPlan(rows, { ...DEFAULTS, boundary: "optimistic" }).plan;
  expect(strict.winBackTool).toBe(2);
  expect(loose.winBackTool).toBe(1);
  const rich = bestPlan(rows, { ...DEFAULTS, budget: 90000 });
  expect(rich.plan.version).toBe("hold");
  const none = bestPlan(rows, { ...DEFAULTS, budget: 0 });
  expect(none.result.cost).toBe(0);
  expect(none.next!.extra).toBeGreaterThan(0);
});

test("the sample survives a round trip through CSV", () => {
  expect(parseTrial(toCsv(rows))).toEqual({ rows, errors: [] });
});

test("the sample is the same on each call", () => expect(sampleTrial()).toEqual(rows));

test("the note carries each claim with its status", () => {
  const r = evaluate(rows, DEFAULTS, NO_REPAIR);
  const n = noteFor(r, r, [], DEFAULTS);
  expect(n.claims.map((c) => c.id)).toEqual(r.claims.map((c) => c.id));
  expect(n.claims.map((c) => c.status)).toEqual(r.claims.map((c) => c.status));
});

test("the note opens with today and keeps the repaired trial apart from it", () => {
  const now = evaluate(rows, DEFAULTS, NO_REPAIR), b = bestPlan(rows, DEFAULTS);
  const n = noteFor(now, b.result, ["Test students in 2 schools."], DEFAULTS);
  expect(n.opening).toContain("4 of 22 tool schools and 1 of 22 comparison schools have left");
  expect(n.opening).toMatch(/expected effect is 52%; the proposal planned 81%\. If the steps below succeed, that chance becomes 81%/);
});

test("a plan over budget is not put to the funder as if the money were there", () => {
  const r = evaluate(rows, DEFAULTS, { ...NO_REPAIR, winBackTool: 3, records: true, version: "split" });
  expect(noteFor(r, r, ["Steps."], DEFAULTS).plan).toBe("What we propose, for $81,000, which is $21,000 more than the $60,000 we have: Steps.");
  expect(noteFor(r, r, ["Steps."], { ...DEFAULTS, budget: 81000 }).plan).toBe("What we propose, for $81,000 of $81,000: Steps.");
});

test("a large file with many lost schools is answered quickly and asks for no more schools than needed", () => {
  const big: Student[] = [];
  for (let j = 0; j < 400; j++)
    for (let i = 0; i < 20; i++)
      big.push({
        school: `S${j}`, district: `D${j % 8 < 4 ? 1 : 2}`, tool: j % 2 === 0, student: `${i}`, schoolStatus: j % 2 === 0 && j % 10 < 4 ? "left" : "in",
        enrolled: true, learner: i < 5, pretest: (i % 5) + (j % 3), minutesNamed: 400, minutesUpdated: 400, chatbot: false,
      });
  const start = performance.now(), s = { ...DEFAULTS, budget: 1e6 }, b = bestPlan(big, s);
  expect(performance.now() - start).toBeLessThan(5000);
  expect(b.result.rating).toBe("full");
  expect(evaluate(big, s, { ...b.plan, winBackTool: b.plan.winBackTool - 1 }).rating).not.toBe("full");
});
