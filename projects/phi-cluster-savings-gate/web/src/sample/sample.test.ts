import { expect, it } from "vitest";
import { parseProposals, type Proposal } from "../engine/input";
import { bestSet, evaluate, fixFor, prepare } from "../engine/plan";
import { sample, sampleTicked } from ".";

// The guided path of the README, step by step.
const p = prepare(sample);
const all = parseProposals(sample.proposals);
const pick = (ids: string[], from: Proposal[] = all) => from.filter((x) => ids.includes(x.id));

it("starts clean: today's cluster has no problem of its own", () => {
  expect([p.todayFindings, p.today.removed, p.warnings]).toEqual([[], [], []]);
});

it("holds four changes that each pass alone", () => {
  for (const x of pick(sampleTicked)) expect(evaluate(p, [x]).verdict).not.toBe("hold");
  const e = evaluate(p, pick(sampleTicked));
  expect([e.verdict, Math.round(e.saving)]).toEqual(["hold", 9532]);
  expect(e.losses.filter((l) => l.short.length).map((l) => l.name)).toEqual(["us-east-1b"]);
});

it("finds the best safe set, then a better one once the autoscaler change is repaired", () => {
  const first = bestSet(p, all, 6);
  expect(first.chosen).toEqual(["claims-batch-cpu", "report-builder-spot", "converter-budget"]);
  expect([Math.round(first.evaluation.saving), first.days]).toEqual([6589, 4]);

  // On its own this change saves nothing; without it no general node can be drained.
  expect(first.evaluation.saving - evaluate(p, pick(first.chosen.filter((x) => x !== "converter-budget"))).saving).toBeGreaterThan(3000);

  const raw = pick(["eligibility-cpu"])[0];
  expect(Math.round(evaluate(p, [raw]).saving)).toBe(0);
  const fixed = fixFor(p, raw)!.proposal;
  expect(Math.round(evaluate(p, [fixed]).saving)).toBe(2943);

  const now = all.map((x) => (x.id === fixed.id ? fixed : x));
  expect(Math.round(bestSet(p, now, 6).evaluation.saving)).toBe(9532);
  const week = bestSet(p, now, 7);
  expect([week.chosen.length, Math.round(week.evaluation.saving)]).toEqual([5, 11106]);
  // The repair is also what makes the two right-sizings safe together.
  expect(week.role.find((r) => r.id === "eligibility-cpu")!.reason).toMatch(/not safe/);
  expect(week.evaluation.why).toMatch(/already committed/);
});
