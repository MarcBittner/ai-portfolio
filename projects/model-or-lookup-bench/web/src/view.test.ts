import { describe, expect, it } from "vitest";
import type { Plan, Repeated, Rule, Setup, State } from "./types";
import { addRule, dropRule, firstTry, next, openMonth, readSaved } from "./view";

const habit: Rule = { kind: "item", customer: "C-1", written: "BV-15", enter: "IV-15" };
const found: Repeated = { ...habit, customer: "C-1", written: "BV-15", kind: "item", name: "Brightwater", orders: ["1", "2", "3"], model_too: 3 };
const plan = (over: Partial<Plan>): Plan => ({
  months: ["October", "November", "December"].map((name, index) => ({ index, name, orders: 120, state: "practice" })),
  proven: false, basis: ["October"], orders: 120, steps: [], changed: [], repeated: [], unopened: [1, 2], rules: [],
  totals: { hand: 0, plan: 0, hand_minutes: 0, plan_minutes: 0, model_wrong: 0, plan_wrong: 0 }, sheet: "", ...over,
});

describe("what to do next", () => {
  it("puts a repeated mistake before any check", () => {
    const n = next(plan({ repeated: [found] }));
    expect(n.do).toBe("mistake");
    expect(n.text).toContain("gets all 3 wrong too");
  });
  it("says when the model did not make the mistake", () =>
    expect(next(plan({ repeated: [{ ...found, model_too: 0 }] })).text).toContain("did not enter these wrong"));
  it("offers the first unopened month", () =>
    expect(next(plan({ unopened: [2] }))).toMatchObject({ do: "check", month: 2, button: "Check on December" }));
  it("says plainly when nothing is left to prove the plan with", () =>
    expect(next(plan({ unopened: [] })).text).toContain("prove nothing"));
  it("goes to the sheet once proven", () => expect(next(plan({ proven: true })).do).toBe("sheet"));
});

describe("rules", () => {
  it("replaces the rule for the same customer and code", () => {
    const ask = { ...habit, enter: "ask" };
    expect(addRule([habit], ask)).toEqual([ask]);
    expect(addRule([habit], { ...habit, customer: null })).toHaveLength(2);
    expect(dropRule([habit], ask)).toEqual([]);
  });
  it("starts the form with everybody", () => expect(firstTry(found).customer).toBeNull());
});

describe("opening a month", () => {
  it("counts a double press once", () => {
    const s = { rules: [habit], opened: [] } as unknown as State;
    const once = openMonth(s, 1);
    expect(once.opened).toEqual([{ month: 1, rules: [habit] }]);
    expect(openMonth(once, 1)).toBe(once);
  });
});

describe("saved work", () => {
  const setup = { money: { volume: 1, hourly: 2, slip: 0.1, model_price: 0 }, steps: { po: { minutes: 1 } } } as unknown as Setup;
  it("survives rubbish", () => {
    for (const raw of [null, "", "{", "[]", '{"rules":1}']) expect(readSaved(raw, setup).rules).toEqual([]);
  });
  it("keeps good numbers and drops bad ones", () => {
    const s = readSaved('{"rules":[],"opened":[],"money":{"volume":9,"hourly":"x"}}', setup);
    expect([s.money.volume, s.money.hourly]).toEqual([9, 2]);
  });
});
