import { describe, expect, it } from "vitest";
import { delta, money } from "./money";

describe("money", () => {
  it("formats minor units in the booking's currency", () => {
    expect(money(123456, "USD")).toBe("$1,234.56");
    expect(money(5, "EUR")).toBe("€0.05");
  });
  it("shows the direction of a difference", () => {
    expect(delta(100, 101, "USD")).toBe("+$0.01");
    expect(delta(101, 100, "USD")).toBe("−$0.01");
    expect(delta(1, 1, "USD")).toBe("no change");
  });
});
