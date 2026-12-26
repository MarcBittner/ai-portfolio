import { describe, expect, it } from "vitest";
import { candidates, doubts, nextStep, pick, replay, upperBound } from "./engine";
import { DEFAULT_LIMITS as L, reasons, routeOf } from "./guidelines";
import { CURRENT_RULE } from "./rules";
import type { Doc, FactId, Facts, Reading, Rule, Submission, Value } from "./types";

const SAFE: Facts = { ops: "Office", tiv: 2_000_000, coast: 40, roof: 5, sprinklers: "yes", losses: 0 };
const DOCS: Doc[] = [
  { title: "Application", from: "broker", date: "2026-12-10", lines: [] },
  { title: "Inspection", from: "outside", date: "2026-11-10", lines: [] },
  { title: "Old report", from: "outside", date: "2025-06-01", lines: [] },
];
/** A file where every fact is read once from the inspection, except where `reads` says otherwise. */
function file(reads: Partial<Record<FactId, [Value, number, number][]>>, truth: Partial<Facts> = {}): Submission {
  const readings: Reading[] = (Object.keys(SAFE) as FactId[]).flatMap((fact) =>
    (reads[fact] ?? [[SAFE[fact], 1, 95]]).map(([value, doc, conf]) => ({ fact, value, doc, conf, quote: "" })),
  );
  return { id: "x", insured: "X", place: "", asOf: "2026-12-18", docs: DOCS, readings, truth: { ...SAFE, ...truth } };
}
const rule = (r: Partial<Rule>): Rule => ({ ...CURRENT_RULE, lowConfidence: false, ask: "decisive", ...r });

describe("guidelines, at their edges", () => {
  const route = (f: Partial<Facts>) => routeOf({ ...SAFE, ...f }, L);
  it.each<[Partial<Facts>, string]>([
    [{}, "Quote"],
    [{ tiv: 25_000_000 }, "Quote"],
    [{ tiv: 25_000_001 }, "Refer"],
    [{ coast: 5, roof: 15 }, "Quote"],
    [{ coast: 5, roof: 16 }, "Decline"],
    [{ coast: 5.1, roof: 60 }, "Quote"],
    [{ coast: 5, tiv: 10_000_001 }, "Refer"],
    [{ ops: "Bakery", sprinklers: "no", tiv: 5_000_000 }, "Quote"],
    [{ ops: "Bakery", sprinklers: "no", tiv: 5_000_001 }, "Refer"],
    [{ losses: 250_001 }, "Refer"],
    [{ losses: 750_001 }, "Decline"],
    [{ ops: "Nightclub", tiv: 30_000_000 }, "Decline"],
  ])("%j is %s", (f, want) => expect(route(f)).toBe(want));
});

it("names only the reasons that hold whatever the open facts turn out to be", () => {
  const texts = (...fs: Partial<Facts>[]) => reasons(fs.map((f) => ({ ...SAFE, ...f })), "Decline", L).map((h) => h.text);
  expect(texts({ ops: "Nightclub", losses: 800_000 })).toHaveLength(2);
  expect(texts({ ops: "Nightclub", losses: 800_000 }, { ops: "Nightclub", losses: 0 })).toEqual(["Nightclub is outside appetite"]);
});

describe("what counts as in doubt", () => {
  it("takes the most confident reading and sees a second source disagree", () => {
    const s = file({ tiv: [[4e6, 0, 90], [27e6, 1, 70]] });
    expect(pick(s, "tiv")?.value).toBe(4e6);
    expect(doubts(s, "tiv", rule({ disagree: true }))).toEqual(["disagree"]);
    expect(doubts(s, "tiv", rule({}))).toEqual([]);
  });
  it("counts a fact as stale only when no fresh source backs it", () => {
    expect(doubts(file({ roof: [[5, 2, 95]] }), "roof", rule({ stale: true }))).toEqual(["stale"]);
    expect(doubts(file({ roof: [[5, 2, 95], [5, 1, 60]] }), "roof", rule({ stale: true }))).toEqual([]);
  });
  it("never ages the distance to the coast", () => {
    expect(doubts(file({ coast: [[40, 2, 95]] }), "coast", rule({ stale: true }))).toEqual([]);
  });
  it("lets a lone doubtful reading mean any range, but two readings only what they say", () => {
    const low = rule({ lowConfidence: true });
    expect(candidates(file({ tiv: [[2e6, 1, 50]] }), "tiv", low, L)).toHaveLength(4);
    expect(candidates(file({ tiv: [[2e6, 0, 50], [3e6, 1, 40]] }), "tiv", low, L).map((c) => c.value)).toEqual([2e6, 3e6]);
  });
});

describe("when to ask", () => {
  const on = rule({ disagree: true });
  it("stays quiet when both readings lead to the same decision", () => {
    expect(nextStep(file({ tiv: [[3.9e6, 0, 90], [4.4e6, 1, 80]] }), on, L, {}).kind).toBe("done");
  });
  it("asks when they do not, and shows where each answer leads", () => {
    const step = nextStep(file({ tiv: [[24.1e6, 0, 90], [27.9e6, 1, 80]] }), on, L, {});
    expect(step.kind === "ask" && [step.fact, step.options.map((o) => o.routes)]).toEqual(["tiv", [["Quote"], ["Refer"]]]);
  });
  it("sees two harmless-looking doubts that only matter together", () => {
    const s = file({ coast: [[3, 0, 90], [9, 1, 80]], roof: [[10, 0, 90], [22, 1, 80]] });
    expect(nextStep(s, on, L, {}).kind).toBe("ask");
    expect(nextStep(s, on, L, { coast: 9 }).kind).toBe("done");
    expect(nextStep(s, on, L, { coast: 3 })).toMatchObject({ kind: "ask", fact: "roof" });
  });
  it("does not chase a missing fact on a file that is declined anyway", () => {
    const step = nextStep(file({ ops: [["Nightclub", 1, 95]], losses: [] }), on, L, {});
    expect(step).toMatchObject({ kind: "done", route: "Decline" });
  });
  it("asks for the same missing fact when it decides", () => {
    expect(nextStep(file({ losses: [] }), on, L, {})).toMatchObject({ kind: "ask", fact: "losses" });
  });
  it("asks for a confirmation of a decline once, and not after a person already answered", () => {
    const r = rule({ disagree: true, confirmDeclines: true });
    expect(nextStep(file({ ops: [["Nightclub", 1, 95]] }), r, L, {}).kind).toBe("confirm");
    expect(nextStep(file({ ops: [["Nightclub", 1, 95], ["Office", 0, 80]] }), r, L, { ops: "Nightclub" }).kind).toBe("done");
  });
});

describe("replay", () => {
  it("lets a wrong decision through when nothing the rule watches is in doubt", () => {
    const s = file({ tiv: [[4e6, 0, 95], [27e6, 1, 90]] }, { tiv: 27e6 });
    expect(replay(s, rule({}), L)).toMatchObject({ wrong: true, questions: [], route: "Quote", right: "Refer" });
    expect(replay(s, rule({ disagree: true }), L)).toMatchObject({ wrong: false, saved: true });
  });
  it("marks a question that could not have changed the decision", () => {
    const s = file({ roof: [[5, 1, 50]] });
    expect(replay(s, CURRENT_RULE, L).questions).toEqual([{ fact: "roof", decisive: false }]);
  });
});

it("bounds an error rate from a small sample (0 of 24 by hand: 1 - 0.05^(1/24) = 11.7%)", () => {
  expect(upperBound(0, 24)).toBeCloseTo(0.1174, 3);
  expect(upperBound(1, 24)).toBeCloseTo(0.1829, 3);
  expect(upperBound(24, 24)).toBe(1);
});
