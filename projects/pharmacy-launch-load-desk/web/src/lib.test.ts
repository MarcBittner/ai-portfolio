import sample from "../../src/launchload/sample.json";
import { describe, expect, it } from "vitest";
import { fromText, toText } from "./csv";
import { band, changes, usd } from "./fmt";
import type { Scenario, View } from "./types";

const s = sample as unknown as Scenario;

describe("pasted work list", () => {
  it("gives the same list back after a trip through a spreadsheet", () => {
    const back = fromText(toText(s), s);
    expect(back.map((i) => i.id)).toEqual(s.items.map((i) => i.id));
    back.forEach((b, n) => {
      const a = s.items[n] as unknown as Record<string, unknown>;
      for (const k of Object.keys(a)) expect([a.name, k, (b as unknown as Record<string, unknown>)[k]]).toEqual([a.name, k, a[k]]);
    });
  });
  it("reads commas, quotes, money and a new item", () => {
    const got = fromText('Name,Kind,Date,Prescriptions a week,Cost per week late,Effort: Cloud platform,After\n' +
      '"Eye care, brand",launch,2027-03-01,"4,000","$1,500",12,New pipe\nNew pipe,fix,,,,3,', s);
    expect(got[0]).toMatchObject({ name: "Eye care, brand", volume: 4000, delay_cost: 1500, effort: { cloud: 12 }, after: ["new-pipe"] });
  });
  it.each([
    ["Name\tKind\nA\tparty", "Line 2"], ["Name\tKind\nA\tlaunch", "2027-03-01"], ["Name\tKind\tGoal\nA\tfix\t1", "Goal"],
    ["Name\tKind\tTest weeks\nA\tfix\tsoon", "not a number"], ["Name\tKind\tAfter\nA\tfix\tB", '"B" is not in the list'],
    ["", "header line"], ["Name\tKind", "at least one"], ["Name\tKind\tRaises step\nA\tfix\tMoon", "Moon"],
  ])("explains what is wrong in %j", (text, says) => expect(() => fromText(text, s)).toThrow(says));
});

describe("what changed", () => {
  const view = (state: string, late: number, net: number) => ({ launches: [{ id: "a", name: "A", state }], work: [], late, net }) as unknown as View;
  it("names moves, late prescriptions and money", () => {
    expect(changes(view("3 May", 0, 10), view("not this half", 5, -20))).toEqual(
      ["A: 3 May → not this half.", "Late prescriptions: 0 → 5.", "Earned over 26 weeks: $10 → -$20."]);
    expect(changes(view("3 May", 0, 10), view("3 May", 0, 10))).toEqual([]);
  });
  it("puts loads in the right band", () => {
    expect([0.9, 0.901, 1, 1.01].map((x) => band(x, 10))).toEqual(["ok", "tight", "tight", "over"]);
    expect(usd(-1200)).toBe("-$1,200");
  });
});
