import { describe, expect, it } from "vitest";
import { basis, todayBasis, byKind, difference, load, money, move, news, says, save, shortText, signed, toCsv, verdict, type Choice, type Inputs, type Plan } from "./plan";

const c = (id: string, kind: Choice["kind"], live: number | null = null, more: Partial<Choice> = {}): Choice =>
  ({ id, title: id, asked_by: "", due: null, running: false, kind, start: null, live, hours_gained: 0, value: 0, spend: 0, reason: "", ...more });
const plan = (choices: Choice[], more: Partial<Plan> = {}): Plan => ({
  fits: true, proven_best: true, impossible: [], shortages: [], money_short: 0, value: 0, spend: 0, contractor_cost: 0, hours_back_at_end: 0, months: [], choices, ...more });

describe("the words of the page", () => {
  it("counts the decisions", () => {
    expect(verdict(plan([c("a", "buy", 2), c("b", "build", 3), c("d", "wait"), c("e", "buy", 4)]))).toBe("Build 1, buy 2, not now 1");
  });
  it("lists what a new fact changed and counts mere shifts in time", () => {
    const d = difference(plan([c("a", "build", 7), c("b", "wait"), c("d", "buy", 2)], { value: 100 }), plan([c("a", "buy", 5), c("b", "build", 6), c("d", "buy", 4), c("new", "buy", 2)], { value: 350 }));
    expect(d).toEqual({ otherList: true, value: 250, shifted: 1, moved: [
      { title: "a", was: "build, live in month 7", now: "buy, live in month 5" }, { title: "b", was: "not now", now: "build, live in month 6" }] });
  });
  it("puts a shortage in one phrase", () => {
    expect(shortText(plan([], { shortages: [{ skill: "security", month: 2, hours: 110.3 }, { skill: "security", month: 3, hours: 60 }, { skill: "data", month: 1, hours: 5 }] })))
      .toBe("60 to 110 security hours in months 2, 3; 5 data hours in month 1");
    expect(shortText(plan([], { shortages: [1, 2, 3].map((month) => ({ skill: "data" as const, month, hours: 5 })) }))).toBe("5 data hours in months 1 to 3");
  });
  it("does not call a small shortage zero", () => {
    const short = (h: number) => shortText(plan([], { shortages: [{ skill: "data", month: 1, hours: h }] }));
    expect([short(0.2), short(0.9), short(1.6)]).toEqual(["under 1 data hour in month 1", "1 data hour in month 1", "2 data hours in month 1"]);
  });
  it("names only the new month when nothing else changed", () => {
    expect(move("buy, live in month 5", "buy, live in month 7")).toBe("buy, live in month 5 → 7");
    expect(move("buy, live in month 5", "not now")).toBe("buy, live in month 5 → not now");
    expect(move("stop, gone in month 2", "buy, live in month 3")).toBe("stop, gone in month 2 → buy, live in month 3");
  });
  it("offers news only while it is news", () => {
    const person = (name: string, skill: string) => ({ name, skill, hours: 1, leaves_after: null });
    const i = { hires: 12, people: [person("A", "data"), person("B", "data"), person("C", "security")],
      items: [{ id: "x", title: "X", agreement: null, options: [{ health_data: true }] }] } as unknown as Inputs;
    const all = news(i);
    expect(all.map((n) => n.what)).toEqual(["X: agreement in force from month 2", "The only security person leaves after month 1", "24 new hires a month"]);
    expect(news({ ...i, ...all[0].part, ...all[1].part, hires: 0 })).toEqual([]);
  });
  it("writes money and stops", () => {
    expect([money(-1234.4), signed(500), signed(-500), signed(0)]).toEqual(["−$1,234", "+$500", "−$500", "$0"]);
    expect(says(c("x", "stop", 2))).toBe("stop, gone in month 2");
  });
  it("sorts duties first, then by decision and worth", () => {
    expect(byKind(plan([c("w", "wait"), c("s", "stop", 2), c("b1", "buy", 2, { value: 1 }), c("b2", "buy", 2, { value: 9 }), c("d", "buy", 3, { due: 3 })])).map((x) => x.id)).toEqual(["d", "b2", "b1", "s", "w"]);
  });
});

describe("the reader's own facts", () => {
  const inputs = { people: [], load: {}, items: [{ id: "a", title: 'A, "b"', asked_by: "x", due: null, needs: "", agreement: 2,
    options: [{ kind: "buy", effort: { data: 5 }, months: 2, once: 1, monthly: 2, hours_back: 3, upkeep: { support: -4 }, health_data: true }] }] } as unknown as Inputs;
  it("writes the table with quotes where they are needed", () => {
    expect(toCsv(inputs.items).split("\n")[1]).toBe('"A, ""b""",x,,,2,buy,2,1,2,3,yes,0,0,0,5,0,-4,0,0');
  });
  it("shows what goes into an option", () => {
    expect(basis(inputs.items[0], inputs.items[0].options[0]).join(" ")).toBe(
      "Work: 5 data hours over 2 months. Price: $1 once, $2 a month. Takes 4 support hours a month off daily work. Gives staff 3 hours a month. The vendor gets health records.");
  });
  it("shows what something costs today", () => {
    expect(todayBasis({ upkeep: { data: 34, support: 0 }, monthly: 1900, hours_back: 35 })).toBe("Today: $1,900 a month, 34 data hours of IT upkeep a month. It gives staff 35 hours a month.");
    expect(todayBasis(undefined)).toBe("");
  });
  it("keeps them over a reload and ignores broken storage", () => {
    const box: Record<string, string> = {};
    const store = { getItem: (k: string) => box[k] ?? null, setItem: (k: string, v: string) => { box[k] = v; }, removeItem: (k: string) => { delete box[k]; } };
    save(store, inputs);
    expect(load(store)).toEqual(inputs);
    save(store, null);
    expect(load(store)).toBeNull();
    expect(load({ getItem: () => "{" })).toBeNull();
    expect(load({ getItem: () => '{"items":[{}],"people":[],"load":{}}' })).toBeNull();
  });
});
