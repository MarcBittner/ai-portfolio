import { describe, expect, it } from "vitest";
import type { FieldPlan, Option, Plan } from "./types";
import { answerOf, changes, mark, optionName, unseen, whyMode, whyNot } from "./words";

const option = (o: Partial<Option>): Option => ({
  option: "small", right: 40, wrong: 0, missed: 0, empty: 0, upper: 7.2, proven: true, mode: "auto", needed: null, states: "",
  swap: { total: 0, bill: 0, hours: 0, over_budget: false, new_bill: 0 }, ...o,
});
const field = (o: Partial<Option>, more: Option[] = [], limit = 10): FieldPlan => {
  const c = option(o);
  return { chosen: c.option, mode: c.mode, pinned: false, limit, options: [c, ...more] };
};
const richer = option({ option: "small+large", swap: { total: -9476, bill: 1024, hours: -175, over_budget: true, new_bill: 3507 } });

describe("reasons", () => {
  it("names the sample that would clear a field", () => {
    const text = whyMode(field({ wrong: 1, upper: 11.3, proven: false, mode: "confirm", needed: 46 }), 40);
    expect(text).toContain("up to 11.3 wrong in 100, over your limit of 10");
    expect(text).toContain("46 labelled calls");
  });
  it("says what the budget keeps out", () => {
    expect(whyNot(field({}, [richer]), 2500)).toBe(
      "Small model, then large model would save $9,476 a month, but lifts the model bill to $3,507. The budget is $2,500.");
    expect(whyNot(field({}), 2500)).toBe("");
  });
  it("reports only what changed", () => {
    const plan = (f: FieldPlan) => ({ fields: { a: f }, n: 40, budget: 2500 }) as unknown as Plan;
    expect(changes(plan(field({})), plan(field({})), { a: "Fleet size" })).toEqual([]);
    const got = changes(plan(field({ option: "small+large" })), plan(field({}, [richer])), { a: "Fleet size" });
    expect(got).toHaveLength(1);
    expect(got[0]).toContain("Fleet size: small model, then large model became small model.");
  });
  it("names the errors the test cannot rule out", () => {
    const text = unseen({ unseen_wrong: 0, unseen_upper: 75766.2, unseen_upper_cost: 378831 });
    expect(text).toContain("the table counts none");
    expect(text).toContain("up to 75,766 a month, and repairing those would cost $378,831");
    expect(unseen({ unseen_wrong: 5250, unseen_upper: 9000, unseen_upper_cost: 45000 })).toContain("about 5,250 wrong values");
  });
  it("writes a chain in words", () => expect(optionName("rules+small+large")).toBe("Rules, then small model, then large model"));
});

describe("evidence", () => {
  const a = (state: string, value = "") => ({ C1: { size: { value, quote: "", stopped: "", state } } });
  it("shows the first part that found a value, right or wrong", () => {
    const all = { rules: a("W", "45"), small: a("R", "38") };
    expect(answerOf("rules+small", "C1", "size", all).answer?.value).toBe("45");
    expect(answerOf("rules+small", "C1", "size", { ...all, rules: a("M") }).by).toBe("small");
  });
  it("marks a quote whatever its case", () => {
    expect(mark("Buyer: We run 46 trucks.", "we run 46")).toEqual(["Buyer: ", "We run 46", " trucks."]);
    expect(mark("abc", "zz")).toEqual(["abc", "", ""]);
  });
});
