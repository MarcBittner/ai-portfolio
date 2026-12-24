import { describe, expect, it } from "vitest";
import type { Load, Row } from "./types";
import { atWind, factorAt, money, numberProblem, signed, status } from "./view";

const loads: Load[] = [
  { name: "Conductors", height_ft: 38, wind_lb: 100, wind_moment: 3800, steady_moment: 1000 },
  { name: "Pole", height_ft: 16, wind_lb: 50, wind_moment: 800, steady_moment: 0 },
];

describe("wind slider", () => {
  it("gives the rule's numbers at the rule's wind", () => {
    expect(factorAt(loads, 11200, 56, 56)).toBeCloseTo(2);
  });
  it("squares the speed and leaves steady loads alone", () => {
    const [wires, pole] = atWind(loads, 50, 100);
    expect(wires.moment).toBe(3800 * 4 + 1000);
    expect(pole.moment).toBe(3200);
  });
});

describe("words", () => {
  const row = { decision: "keep", proven: true, booked: false, used: false, spent_anyway: false, still_open: true, order_id: "1" } as Row;
  it("names what happened to a pole", () => {
    expect(status(row)).toBe("Order still open");
    expect(status({ ...row, proven: false })).toBe("Passes on assumed values only");
    expect(status({ ...row, still_open: false, order_id: null })).toBe("No order found");
  });
  it("formats money", () => {
    expect(money(-1234.6)).toBe("-$1,235");
    expect(signed(12)).toBe("+$12");
  });
});

describe("a typed number", () => {
  it("is refused in the unit the reader typed", () => {
    expect(numberProblem("7", [0, 0.5], { percent: true })).toBe("");
    for (const bad of ["", "abc", "200", "-1"]) expect(numberProblem(bad, [0, 0.5], { percent: true })).toBe("Enter a number from 0 to 50.");
    expect(numberProblem("2.5", [0, 1000], { whole: true })).toBe("Enter a whole number from 0 to 1,000.");
    expect(numberProblem("", [0, 1000], { optional: true })).toBe("");
  });
});
