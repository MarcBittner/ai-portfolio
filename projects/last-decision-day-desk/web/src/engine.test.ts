import { describe, expect, test } from "vitest";
import { best, chain, dateOf, type Event, fit, indexOf, lastDays, type Option, type Plan, run, type Task, waiting } from "./engine";

// Day 0 is Monday 11 January 2027. Days are working days, so day 5 is the next Monday.
const task = (id: string, days: number, after: string[] = [], x: Partial<Task> = {}): Task =>
  ({ id, initiative: "a", name: id, owner: "", team: "", days, was: days, after, ...x });

function plan(tasks: Task[], options: Option[] = [], launches: Record<string, [string, number, number]> = { a: ["z", 9, 10] }): Plan {
  return {
    start: "2027-01-11", tasks, options,
    initiatives: Object.entries(launches).map(([id, [launch, commit, weekly_k]]) => ({
      id, name: id, unit: "", owner: "", strand: "", reported: "green", launch, commit: dateOf("2027-01-11", commit), weekly_k, update: "",
    })),
  };
}
const option = (id: string, x: Partial<Option>): Option =>
  ({ id, task: "b", kind: "cut", label: id, decider: "", lead: 0, amount: 1, cost_k: 0, ...x });
const decide = (id: string, day: number): Event => ({ kind: "decide", option: id, day });

test("working days skip the weekend", () => {
  expect(dateOf("2027-01-11", 4)).toBe("2027-01-15");
  expect(dateOf("2027-01-11", 5)).toBe("2027-01-18");
  expect(indexOf("2027-01-11", "2027-01-18")).toBe(5);
  // A Saturday counts as the Friday before it: work due on Saturday must be done by Friday.
  expect(indexOf("2027-01-11", "2027-01-16")).toBe(4);
  expect(indexOf("2027-01-11", "2027-01-08")).toBe(-1);
});

describe("the forecast", () => {
  test("work starts the working day after everything before it is done", () => {
    // a: days 0-2. b: days 0-4. z waits for both: days 5-6.
    const f = run(plan([task("a", 3), task("b", 5), task("z", 2, ["a", "b"])]), []);
    expect([f.get("a"), f.get("b"), f.get("z")]).toEqual([2, 4, 6]);
  });
  test("a launch with no work of its own is on the day its last input is done", () => {
    expect(run(plan([task("b", 5), task("z", 0, ["b"])]), []).get("z")).toBe(4);
  });
  test("work that cannot start earlier waits", () => {
    expect(run(plan([task("z", 2, [], { notBefore: "2027-01-18" })]), []).get("z")).toBe(6);
  });
  test("news from an update moves the finish by that many days, from the day it is taken in", () => {
    const p = plan([task("b", 5), task("z", 2, ["b"])]);
    expect(run(p, [{ kind: "news", task: "b", day: 3, add: 4 }]).get("z")).toBe(10);
    expect(run(p, [{ kind: "news", task: "b", day: 3, add: -99 }]).get("b")).toBe(2);
  });
  test("a circle is refused", () => {
    expect(() => run(plan([task("b", 1, ["z"]), task("z", 1, ["b"])]), [])).toThrow(/circle/);
  });
});

describe("decisions", () => {
  test("cutting scope takes work away only from what is left", () => {
    const p = plan([task("b", 6), task("z", 1, ["b"])], [option("cut", { amount: 4 })]);
    expect(run(p, [decide("cut", 0)]).get("z")).toBe(2);
    // After 4 days only 2 days are left to cut: b is finished at once, on day 3.
    expect(run(p, [decide("cut", 4)]).get("z")).toBe(4);
  });
  test("help arrives after its lead time and then doubles the speed", () => {
    const p = plan([task("b", 8), task("z", 1, ["b"])], [option("help", { kind: "help", lead: 2, amount: 2 })]);
    // Two days alone, six days left at double speed: three days. b ends on day 4.
    expect(run(p, [decide("help", 0)]).get("b")).toBe(4);
  });
  test("going ahead without an input drops that wait", () => {
    const p = plan([task("b", 8), task("c", 2), task("z", 1, ["b", "c"])], [option("skip", { task: "z", kind: "skip", skips: "b" })]);
    expect(run(p, [decide("skip", 0)]).get("z")).toBe(2);
    expect(run(p, [decide("skip", 5)]).get("z")).toBe(5);
  });
});

describe("the last useful day", () => {
  const p = plan([task("b", 12), task("z", 1, ["b"])], [option("cut", { amount: 5, lead: 1, cost_k: 1 })]);
  test("is the last day on which the decision still saves the date", () => {
    // z must end on day 9, so b must end on day 8: 9 days of work. The cut of 5 needs 5 days left on its first day.
    // Decided on day d it works from day d+1; b then ends no earlier than day d. Decided on day 8: b ends day 8. Day 9 is too late.
    expect(lastDays(p, [], ["cut"], 0).get("cut")).toBe(8);
    expect(run(p, [decide("cut", 8)]).get("z")).toBe(9);
    expect(run(p, [decide("cut", 9)]).get("z")).toBe(10);
  });
  test("is nothing when even today is too late", () => {
    expect(lastDays(plan([task("b", 20), task("z", 1, ["b"])], p.options), [], ["cut"], 0).get("cut")).toBeNull();
  });
});

test("two decisions on one chain: when each is taken on its own last day, the date still holds", () => {
  // b 10, c 6, z 1 end on day 16 and must end on day 11. Both helpers are needed, and they share the slack.
  const p = plan([task("b", 10), task("c", 6, ["b"]), task("z", 1, ["c"])],
    [option("one", { kind: "help", lead: 1, amount: 2 }), option("two", { task: "c", kind: "help", lead: 1, amount: 2 })], { a: ["z", 11, 90] });
  expect(best(p, [], 0).options).toEqual(["one", "two"]);
  const days = lastDays(p, [], ["one", "two"], 0);
  const all = (shift: Record<string, number> = {}) => run(p, ["one", "two"].map((o) => decide(o, days.get(o)! + (shift[o] ?? 0)))).get("z")!;
  expect(all()).toBeLessThanOrEqual(11);
  expect(all({ one: 1 })).toBeGreaterThan(11);
  expect(all({ two: 1 })).toBeGreaterThan(11);
});

describe("news about a finish date", () => {
  const p = plan([task("b", 10), task("z", 1, ["b"])], [option("help", { kind: "help", amount: 2 })]);
  test("lands on that date, also when the work runs twice as fast", () => {
    const now = [decide("help", 0)];
    const add = fit(p, now, "b", 0, 8)!;
    expect(run(p, [...now, { kind: "news", task: "b", day: 0, add }]).get("b")).toBe(8);
  });
  test("is refused when the work before it ends later, or when it is years away", () => {
    expect(fit(p, [], "z", 0, 5)).toBeNull();
    expect(fit(p, [], "b", 0, 2000)).toBeNull();
  });
});

test("a second helper does not slow the work down", () => {
  const p = plan([task("b", 12), task("z", 1, ["b"])], [option("x", { kind: "help", amount: 3 }), option("y", { kind: "help", amount: 2, lead: 1 })]);
  expect(run(p, [decide("x", 0), decide("y", 0)]).get("b")).toBe(3);
});

describe("which decisions to ask for", () => {
  test("a decision that costs more than the delay is not worth asking for", () => {
    // 3 days late at 10k a week is 6k.
    const t = [task("b", 12), task("z", 1, ["b"])];
    expect(best(plan(t, [option("cut", { amount: 5, cost_k: 7 })]), [], 0).options).toEqual([]);
    const b = best(plan(t, [option("cut", { amount: 5, cost_k: 5 })]), [], 0);
    expect(b.options).toEqual(["cut"]);
    expect(b.cost_k).toBe(5);
  });
  test("one reviewer cannot be lent twice: the more expensive delay wins", () => {
    const tasks = [task("b", 12), task("z", 1, ["b"]), task("c", 12, [], { initiative: "b" }), task("y", 1, ["c"], { initiative: "b" })];
    const p = plan(tasks, [
      option("one", { amount: 5, uses: "reviewer" }), option("two", { task: "c", amount: 5, uses: "reviewer" }),
    ], { a: ["z", 9, 10], b: ["y", 9, 50] });
    expect(best(p, [], 0).options).toEqual(["two"]);
    // Once the reviewer is given away, the other launch can no longer have them.
    expect(best(p, [decide("one", 0)], 0).options).toEqual([]);
  });
  test("waiting costs nothing until the last useful day, then the whole delay", () => {
    const p = plan([task("b", 12), task("z", 1, ["b"])], [option("cut", { amount: 5, lead: 1, cost_k: 1 })]);
    const w = waiting(p, [], 0, 12);
    expect(w.slice(0, 9)).toEqual(Array(9).fill(1));
    // Decided on day 9 the launch is one day late: 2k and the 1k for the decision. From day 11 it is not worth it: 6k.
    expect(w.slice(9, 13)).toEqual([3, 5, 6, 6]);
  });
});

test("the chain names the work that sets the launch date, and the slips on it", () => {
  const p = plan([task("a", 2), task("b", 6, ["a"], { was: 3 }), task("c", 4), task("z", 1, ["b", "c"])]);
  expect(chain(p, [], "a").map((t) => t.id)).toEqual(["a", "b", "z"]);
});
