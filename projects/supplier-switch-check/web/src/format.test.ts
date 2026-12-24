import { expect, it } from "vitest";
import type { About } from "./api";
import { change, digits, incomeOf, labelIn, signed, steps, unread } from "./format";

const n = (value: string) => ({ kind: "number" as const, value });
const none = { kind: "none" as const, code: "not_enough_history", sent_as: -9997, reason: "180 of 330 days needed" };

it("writes numbers as the calculator sent them", () => {
  expect(["3206.67", "-1234567.80", "12", "999.00"].map(digits)).toEqual(["3,206.67", "-1,234,567.80", "12", "999.00"]);
  expect(signed("600.00")).toBe("+600.00");
});
it("shows a change only between two numbers", () => {
  expect([change(n("3206.67"), n("3806.67")), change(n("7"), n("5")), change(n("1.10"), n("1.10")), change(n("3900.00"), none), change(none, none)])
    .toEqual(["+600.00", "-2", "", "no number", ""]);
});
it("lets the bar end exactly on the new number", () => {
  const s = steps("3206.67", "3750.00", { kind: "shares", causes: [], shares: [{ cause: "a", share: "600.00" }, { cause: "b", share: "-56.67" }] }, ["old", "new"], (c) => c);
  expect(s.map((x) => [x.kind, x.from, x.to])).toEqual([["total", 0, 320667], ["up", 320667, 380667], ["down", 380667, 375000], ["total", 0, 375000]]);
});

it("names both lengths when two versions of a definition differ in it", () => {
  const attributes = { average_income: { label: "Average monthly income, 12 months", template: "Average monthly income, {months} months", unit: "usd", window: "main" },
    days_of_history: { label: "Days of history", template: "Days of history", unit: "count", window: null } };
  const main = { kind: "trailing_months", months: 12, min_history_days: 330 };
  const definitions = { v1: { note: "", hash: "", main, attributes }, v2: { note: "", hash: "", main, attributes } } as About["definitions"];
  const [v1, v2] = [{ base: "v1", edit: null }, { base: "v2", edit: null }];
  const six = { base: "v2", edit: { ...main, months: 6 } };
  expect(labelIn(definitions, v1, v2, ["v1", "v2"], "average_income")).toBe("Average monthly income, 12 months");
  expect(labelIn(definitions, v1, six, ["v1", "v2-edited"], "average_income")).toBe("Average monthly income, 12 (v1) or 6 (v2-edited) months");
  expect(labelIn(definitions, six, six, ["a", "b"], "average_income")).toBe("Average monthly income, 6 months");
  expect(labelIn(definitions, v1, six, ["v1", "v2-edited"], "days_of_history")).toBe("Days of history");
});
it("puts a missing income into words", () => {
  expect([incomeOf(n("3900.00")), incomeOf(none)]).toEqual(["average monthly income 3,900.00", "no average monthly income (180 of 330 days needed)"]);
});
it("says which file held records nobody could read", () => {
  const side = (not_understood: number) => ({ used: 5, joined: 0, dropped: 0, not_understood });
  expect(unread({ left: side(0), right: side(0) }, ["current file", "new file"])).toBeNull();
  expect(unread({ left: side(1), right: side(0) }, ["current file", "new file"])).toBe("1 record in the current file could not be read and is left out.");
  expect(unread({ left: side(2), right: side(3) }, ["current file", "new file"])).toBe("2 records in the current file and 3 in the new file could not be read and are left out.");
});
