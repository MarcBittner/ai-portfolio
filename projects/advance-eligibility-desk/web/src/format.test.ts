import { describe, expect, it } from "vitest";
import { interval, money, percent } from "./format";

describe("format", () => {
  it("shows money and rates", () => {
    expect(money(125000)).toBe("$1,250");
    expect(money(-4200)).toBe("-$42");
    expect(percent(1, 8)).toBe("12.5%");
    expect(percent(0, 0)).toBe("n/a");
  });
  it("shows the range around a difference", () => {
    expect(interval({ value: 0.05, low: -0.01, high: 0.11 })).toBe("+5.0 points (95% range -1.0 to +11.0)");
  });
});
