import { expect, it } from "vitest";
import { change, digits, signed, steps } from "./format";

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
