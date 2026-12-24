import { describe, expect, it } from "vitest";
import {
  capacity, evaluate, history, instead, optimise, pick, place, replayFree, reserve, sortLog, splitSpend,
  type Data, type Item, type LogLine, type Option, type Person, type Settings,
} from "./engine";

const flat = (n: number) => Array(13).fill(n) as number[];
const item = (code: string, hours: number, more: Partial<Item> = {}): Item => ({
  code, name: code, state: "open", live: null, must: false, due: 13, value: 0, minWeeks: 1, after: null, needs: { Dev: hours }, ...more,
});
const person = (name: string, hours: number, more: Partial<Person> = {}): Person => ({
  name, skill: "Dev", hours, kind: "employee", rate: 100, until: 13, ...more,
});
const line = (week: number, charged: string, type: string, hours: number, about = "", who = "Ann"): LogLine => ({
  week, person: who, charged, ticket: "T", type, about, hours,
});
const settings = (more: Partial<Settings> = {}): Settings => ({
  cover: "avg", warranty: 4, cap: 0, freeze: [], rate: 100, runBudget: 0, changeBudget: 0, choice: {},
  rules: { incident: "run", request: "run", build: "change", defect: "warranty" }, ...more,
});

describe("which book an hour belongs to", () => {
  const data: Data = {
    people: [person("Ann", 40)],
    items: [item("E1", 10), item("S1", 0, { state: "shipped", live: 4 })],
    log: [
      line(1, "E1", "incident", 5),
      line(1, "E1", "build", 6, "E1"),
      line(8, "S1", "defect", 7, "S1"),
      line(9, "S1", "defect", 8, "S1"),
      line(9, "RUN", "build", 3, "E1"),
      line(9, "RUN", "build", 2),
      line(9, "RUN", "defect", 4),
      line(9, "E1", "workshop", 1),
      line(9, "E1", "defect", 9, "E1"),
    ],
  };
  const got = sortLog(data, settings());
  it("follows the ticket, not the charge code", () => {
    expect(got.map((l) => [l.book, l.to, l.moved])).toEqual([
      ["run", "RUN", true],
      ["change", "E1", false],
      ["change", "S1", false],
      ["run", "RUN", true],
      ["change", "E1", true],
      ["change", "NONE", true],
      ["run", "RUN", false],
      ["change", "E1", false],
      ["change", "E1", false],
    ]);
    expect(got[7].unsorted).toBe(true);
  });
  it("moves the edge of the warranty with the setting", () => {
    expect(sortLog(data, settings({ warranty: 5 }))[3].book).toBe("change");
    expect(sortLog(data, settings({ warranty: 3 }))[2].book).toBe("run");
  });
  it("adds run hours per skill and week, before and after sorting", () => {
    expect(history(data, got, "sorted").Dev).toEqual([5, 0, 0, 0, 0, 0, 0, 0, 12]);
    expect(history(data, got, "charged").Dev).toEqual([0, 0, 0, 0, 0, 0, 0, 0, 9]);
  });
});

describe("hours set aside for run work", () => {
  it("takes the average or the week that covers so many weeks", () => {
    const h = { Dev: [30, 10, 40, 20] };
    expect(reserve(h, "avg").Dev).toBe(25);
    expect(reserve(h, 1).Dev).toBe(30);
    expect(reserve(h, 0).Dev).toBe(40);
  });
  it("drops a contractor after the last week", () => {
    const c = capacity([person("Ann", 30), person("Bo", 20, { kind: "contractor", until: 6 })], []);
    expect(c.Dev).toEqual([50, 50, 50, 50, 50, 50, 30, 30, 30, 30, 30, 30, 30]);
  });
});

describe("placing work into the hours that are left", () => {
  const run = (items: Item[], freeze: number[] = [], refund = true, free = flat(10)) => {
    const r = place(items, { Dev: free }, freeze, refund);
    return items.map((i) => r[i.code].land);
  };
  it("lands in the week the last hour is worked", () => expect(run([item("A", 30)])).toEqual([3]));
  it("cannot be hurried below its shortest duration", () => expect(run([item("A", 30, { minWeeks: 5 })])).toEqual([5]));
  it("gives the second item only what the first leaves", () =>
    // A takes 6 a week to week 5. B gets 4 x 5 = 20, then 10 a week: 40 hours are done in week 7.
    expect(run([item("A", 30, { minWeeks: 5 }), item("B", 40)])).toEqual([5, 7]));
  it("starts a dependent item after the other is live", () =>
    expect(run([item("A", 30, { minWeeks: 5 }), item("B", 40, { after: "A" })])).toEqual([5, 9]));
  it("moves a go-live out of a freeze", () => expect(run([item("A", 50)], [5, 6])).toEqual([7]));
  it("has no go-live when the freeze runs to the end of the quarter", () => expect(run([item("A", 120)], [12, 13])).toEqual([null]));
  it("gives the hours back when an item cannot land", () => expect(run([item("A", 140), item("B", 130)])).toEqual([null, 13]));
  it("keeps the hours when work was started and does not land", () =>
    expect(run([item("A", 125, { needs: { Dev: 125, QA: 1 } }), item("B", 10)], [], false)).toEqual([null, null]));
  it("keeps a must-land item even when it cannot land", () =>
    expect(run([item("A", 140, { must: true }), item("B", 10)])).toEqual([null, null]));
});

it("finds the set worth most, not the item worth most", () => {
  // 130 hours. X alone: lands 10, 42 x 1,000 = 42,000, and leaves room for neither other item.
  // Z then Y: 48 x 700 + 39 x 800 = 64,800.
  const items = [item("X", 100, { value: 1000 }), item("Y", 90, { value: 800 }), item("Z", 40, { value: 700 })];
  const order = optimise([], items, { Dev: flat(10) }, []).map((i) => i.code);
  const got = place(order.map((c) => items.find((i) => i.code === c)!), { Dev: flat(10) }, [], true);
  expect([got.X.land, got.Y.land, got.Z.land]).toEqual([null, 13, 4]);
});

it("carries run work that did not fit into the next week", () => {
  const r = replayFree({ Dev: [15, 5, 0] }, { Dev: flat(10) });
  expect(r.free.Dev.slice(0, 5)).toEqual([0, 0, 10, 0, 0]);
  expect(r.backlog.Dev.slice(0, 5)).toEqual([5, 0, 0, 5, 0]);
});

it("replays the last 13 weeks of a longer log", () => {
  const past = [...Array<number>(13).fill(9), ...Array<number>(13).fill(2)];
  expect(replayFree({ Dev: past }, { Dev: flat(10) }).free.Dev).toEqual(flat(8));
});

it("tries only so many orders, so that a large plan does not hold up the page", () => {
  const d = Array.from({ length: 40 }, (_, i) => item(`I${i}`, 20 + ((i * 31) % 60), { value: (i * 7919) % 97 }));
  let reads = 0;
  const watched = d.map((i) => new Proxy(i, { get: (t, k) => { if (k === "minWeeks") reads++; return Reflect.get(t, k); } }));
  expect(optimise([], watched, { Dev: flat(60) }, [], 50)).toHaveLength(40);
  expect(reads).toBeLessThanOrEqual(51 * 40 * 2);
});

it("charges bought hours to run first, as far as run work was short", () => {
  // Weeks 7 to 13: 10 hours at 100. Run needs 12, the team has 10, so 2 hours a week are run.
  const base = { Dev: flat(10) };
  expect(splitSpend([{ skill: "Dev", hours: 10, from: 7, to: 13, rate: 100 }], base, { Dev: 12 })).toEqual({ total: 7000, run: 1400, change: 5600 });
});

describe("ways out", () => {
  // Ann 20 a week, contractor 20 to week 6. Run work: 10 a week on average, 20 in the even weeks and 10 in week 13.
  const data: Data = {
    people: [person("Ann", 20), person("Con", 20, { kind: "contractor", until: 6 })],
    items: [item("M", 230, { must: true, due: 10 }), item("V", 60, { value: 1000, due: 8 })],
    log: [2, 4, 6, 8, 10, 12, 13].map((w) => line(w, "RUN", "incident", w === 13 ? 10 : 20)),
  };
  it("recommends nothing when no option inside the limit lands what must land", () => {
    const e = evaluate(data, settings({ cap: 0, rate: 200 }));
    expect(e.recommended).toBeNull();
    expect(e.options.find((o) => o.id === "none")!.faults.join()).toMatch(/M/);
    expect(e.cheapest!.id).toBe("extend:Con");
  });
  it("recommends the extension once the money is there", () => {
    // Free without help: 30 x 6 + 10 x 7. With it 30 a week: 230 hours are done in week 8.
    const e = evaluate(data, settings({ rate: 200, cap: 14000 }));
    expect(e.recommended!.id).toBe("extend:Con");
    expect(e.recommended!.spend.total).toBe(14000);
    expect(e.recommended!.plan.M.land).toBe(8);
  });
  it("puts an item the reader keeps before the tool's own picks", () => {
    // 20 hours a week and no run work. V (200 h) lands in week 10 and is worth more than K (100 h); both do not fit.
    const d: Data = {
      people: [person("Ann", 20)],
      items: [item("K", 100, { value: 100 }), item("V", 200, { value: 900 })],
      log: [line(13, "K", "build", 1, "K")],
    };
    const best = (choice: Settings["choice"]) => {
      const p = evaluate(d, settings({ choice })).options.find((o) => o.id === "none")!.plan;
      return [p.K.land, p.V.land];
    };
    expect(best({})).toEqual([null, 10]);
    expect(best({ K: "keep" })).toEqual([5, null]);
  });
  it("buys no more contractor hours than the work needs", () => {
    // Ann has 20 a week and no run work. M needs 340 hours by week 13. She gives 260, so 80 are missing: 8 a week x 11 = 88.
    const d: Data = {
      people: [person("Ann", 20)],
      items: [item("M", 340, { must: true, due: 13 })],
      log: [line(13, "M", "build", 1, "M")],
    };
    const r = evaluate(d, settings({ cap: 50000 })).recommended!;
    expect(r.buys).toEqual([{ skill: "Dev", hours: 8, from: 3, to: 13, rate: 100 }]);
    expect(r.idle).toBe(8);
  });
  it("says what it would cost to put a late item first", () => {
    // 10 hours a week. L alone lands in week 3, S in week 13 behind it: 100 hours after 30. S first: week 10, L week 13.
    const d: Data = {
      people: [person("Ann", 10)],
      items: [item("L", 30, { value: 1000, due: 13 }), item("S", 100, { value: 100, due: 5 })],
      log: [line(13, "L", "build", 1, "L")],
    };
    const set = settings();
    const o = evaluate(d, set).options.find((x) => x.id === "none")!;
    // L: 49 x 1,000 against 39 x 1,000. S: 39 x 100 against 42 x 100.
    expect(instead(d, set, o, "S")).toEqual({ land: 10, loss: 9700, plan: expect.objectContaining({ L: expect.objectContaining({ land: 13 }) }) });
    expect(instead(d, set, o, "L")).toBeNull();
  });
  it("takes along what an item waits for when it goes first", () => {
    // Free: 10 a week. Best order: L (30 h), then B (20 h), then S (50 h) after B: weeks 3, 5, 10. First: B week 2, S week 7, L week 10.
    const d: Data = {
      people: [person("Ann", 10)],
      items: [item("L", 30, { value: 1000 }), item("B", 20), item("S", 50, { value: 100, due: 5, after: "B" })],
      log: [line(13, "L", "build", 1, "L")],
    };
    const o = evaluate(d, settings()).options.find((x) => x.id === "none")!;
    expect(o.plan.S.land).toBe(10);
    expect(instead(d, settings(), o, "S")).toMatchObject({ land: 7, loss: 7 * 1000 - 3 * 100 });
  });
  it("leaves out an item the reader stops", () => {
    const e = evaluate(data, settings({ rate: 200, cap: 14000, choice: { V: "stop" } }));
    expect(e.options.find((o) => o.id === "extend:Con")!.plan.V).toMatchObject({ land: null, why: "stopped" });
  });
  it("treats what a must-land item waits for as must-land too", () => {
    const d = { ...data, items: [item("M", 100, { must: true, due: 10, after: "V" }), item("V", 60, { due: 12 })] };
    const e = evaluate(d, settings({ rate: 200, cap: 14000, choice: { V: "stop" } }));
    expect(e.recommended!.plan.V.land).toBe(2);
    expect(e.recommended!.plan.M.land).toBe(6);
  });
});

it("advises a dearer way out only when it is clearly worth more", () => {
  const o = (id: string, total: number, net: number) => ({ id, net, spend: { total, run: 0, change: total } }) as Option;
  expect(pick([o("c", 30, 1106), o("a", 10, 1000), o("b", 20, 1049)])!.id).toBe("c");
  expect(pick([o("a", 10, 1000), o("b", 20, 1049)])!.id).toBe("a");
  expect(pick([o("a", 10, -100), o("b", 20, -50)])!.id).toBe("b");
  expect(pick([])).toBeNull();
});

it("does not take a type or a skill for something built into the language", () => {
  const data: Data = {
    people: [person("Ann", 40, { skill: "constructor" })],
    items: [item("A", 0, { needs: { constructor: 40 } })],
    log: [line(1, "A", "constructor", 5)],
  };
  const e = evaluate(data, settings());
  expect(e.sorted[0].unsorted).toBe(true);
  expect(e.recommended!.plan.A.land).toBe(1);
});

it("leaves out an item without hours that waits for one landing in the last week", () => {
  const p = place([item("A", 130), item("B", 0, { after: "A" })], { Dev: flat(10) }, [], true);
  expect(p.A.land).toBe(13);
  expect(p.B).toMatchObject({ land: null, why: "duration" });
});
