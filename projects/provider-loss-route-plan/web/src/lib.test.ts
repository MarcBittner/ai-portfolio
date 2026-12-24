import { describe, expect, it } from "vitest";
import { accepted, broken, Desk, FRESH, margin, nextStep, percent, restore, Route, Run, withDedicated } from "./lib";

const run = (over: Partial<Run>) => ({ routes: {}, load: {}, refusing: [], unserved: 0, broken: 0, cost_day: 0, revenue_day: 0, ...over }) as Run;
const route = (id: string, peak: number) => ({ id, peak_ktpm: peak }) as Route;
const desk = (worst: number, tools: boolean) => ({
  today: { worst: "A", worst_lost: 50 }, plan: { worst: "A", worst_lost: worst }, after_fix: { B: {} },
  providers: [{ id: "A", contract: { tools: true } }, { id: "B", contract: { tools } }],
}) as unknown as Desk;

describe("the guided path", () => {
  it("goes loss, plan, evidence, fix, order", () => {
    const go = (...a: Parameters<typeof nextStep>) => nextStep(...a).go;
    expect(go(desk(3, false), "today", null, null, false)).toBe("lose");
    expect(go(desk(3, false), "today", "A", null, false)).toBe("plan");
    expect(go(desk(3, false), "plan", "A", null, false)).toBe("provider");
    expect(go(desk(3, false), "plan", "A", "B", false)).toBe("fix");
    expect(go(desk(0, true), "plan", "A", "B", false)).toBe("order");
    expect(go(desk(0, true), "plan", "A", "B", true)).toBe(null);
  });
});

describe("numbers", () => {
  it("adds up why answers are broken over all routes", () => {
    const r = run({ routes: {
      a: { shares: { X: 50 }, bad: { X: "tool calls break" }, unserved: 0, broken: 0, revenue_day: 0, cost_day: 0 },
      b: { shares: { X: 100 }, bad: { X: "tool calls break" }, unserved: 0, broken: 0, revenue_day: 0, cost_day: 0 } } });
    // 50 of 100 and 100 of 100 over 200 tokens: 75%
    expect(broken(r, [route("a", 100), route("b", 100)])).toEqual(["75% of tokens get a tool call that breaks"]);
  });
  it("charges a dedicated endpoint to the routes that use it", () => {
    const d = { routes: [route("a", 100)], dedicated: [{ id: "own", cost_day: 30, used: 0, by_token: 0 }] } as unknown as Desk;
    const r = run({ load: { own: 100 }, routes: { a: { shares: { own: 100 }, bad: {}, unserved: 0, broken: 0, revenue_day: 40, cost_day: 0 } } });
    expect(margin(withDedicated(d, r, "a"))).toBe(25);
  });
  it("does not round a small loss to zero", () => expect(percent(0.4)).toBe("under 1%"));
});

describe("what is left of a loss", () => {
  it("is accepted only when the setting allows it", () => {
    expect(accepted(100, 3)).toBe(false);
    expect(accepted(99, 3)).toBe(false);
    expect(accepted(90, 10)).toBe(true);
    expect(accepted(85, 14)).toBe(true);
  });
});

describe("restore", () => {
  it("starts fresh from rubbish", () => {
    for (const bad of [null, "{", "null", "{}", '{"recordings":{},"survive":900,"spare":5}']) expect(restore(bad)).toEqual(FRESH);
  });
});
