import { describe, expect, it } from "vitest";
import { afterTry, isOpen, planCallback } from "./callback";

const NOON = Date.UTC(2026, 2, 3, 12);

describe("call backs", () => {
  it("are open at noon and closed at night", () => {
    expect(isOpen(NOON)).toBe(true);
    expect(isOpen(NOON + 11 * 3_600_000)).toBe(false);
  });

  it("are planned at once during the day", () => {
    expect(planCallback("+441632960001", NOON).notBefore).toBe(NOON);
  });

  it("are tried again", () => {
    const plan = afterTry(planCallback("+441632960001", NOON), false, NOON);
    expect(plan.state).toBe("planned");
    expect(plan.notBefore).toBeGreaterThan(NOON);
    expect(afterTry(plan, true, NOON).state).toBe("reached");
  });
});
