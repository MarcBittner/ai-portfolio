import { describe, expect, it } from "vitest";
import { chartPoints, money } from "./view";

describe("chart", () => {
  it("keeps an alarm limit above the readings inside the chart", () => {
    const { y, line } = chartPoints([1, 2], [10, null], 100, 50);
    expect(y(10)).toBeGreaterThanOrEqual(0);
    expect(y(10)).toBeLessThan(y(2));
    expect(line.split(" ")).toHaveLength(2);
  });
  it("formats money", () => expect(money(245500)).toBe("$245,500"));
});
