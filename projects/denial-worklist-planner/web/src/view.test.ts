import { describe, expect, it } from "vitest";

import { BUCKET_LABEL, clock, daysLeft, exact, money, percent, reasonCode } from "./view";

describe("the numbers a biller reads", () => {
  it("writes money without cents on the board and with cents in the detail", () => {
    expect(money(2263700)).toBe("$22,637");
    expect(money(-25600)).toBe("-$256");
    expect(exact(37278)).toBe("$372.78");
    expect(exact(0)).toBe("$0.00");
  });

  it("turns an overturn rate into a percentage", () => {
    expect(percent(43 / 48)).toBe("90%");
    expect(percent(0)).toBe("0%");
  });

  it("writes minutes as hours once there are sixty", () => {
    expect(clock(45)).toBe("45 min");
    expect(clock(349)).toBe("5 h 49 min");
    expect(clock(120)).toBe("2 h 0 min");
  });

  it("says how much of the appeal window is left", () => {
    expect(daysLeft(1)).toBe("1 day left");
    expect(daysLeft(12)).toBe("12 days left");
    expect(daysLeft(0)).toBe("closed 0 d ago");
    expect(daysLeft(-3)).toBe("closed 3 d ago");
  });

  it("writes the reason code the way the remittance does", () => {
    expect(reasonCode("CO-16", "N290")).toBe("CO-16 N290");
    expect(reasonCode("CO-45", "")).toBe("CO-45");
  });

  it("labels every bucket the board can show", () => {
    expect(Object.keys(BUCKET_LABEL)).toHaveLength(5);
  });
});
