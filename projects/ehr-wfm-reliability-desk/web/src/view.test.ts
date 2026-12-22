import { describe, expect, it } from "vitest";
import { budget, hoursPerMonth } from "./view";

describe("view", () => {
  it("says when the budget is overspent", () => {
    expect(budget(0.4)).toBe("40% left");
    expect(budget(-0.25)).toBe("Overspent by 25%");
  });

  it("counts only work product teams still do", () => {
    const tasks = [{ owner: "Product team", per_month: 6, minutes: 30 }, { owner: "SRE", per_month: 10, minutes: 60 }];
    expect(hoursPerMonth(tasks)).toBe(3);
  });
});
