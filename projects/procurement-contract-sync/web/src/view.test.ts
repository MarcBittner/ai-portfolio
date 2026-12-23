import { describe, expect, it } from "vitest";
import { money, used } from "./view";

describe("view", () => {
  it("formats money and caps the limit bar", () => {
    expect(money(18400)).toBe("$18,400.00");
    expect(used(30, 120)).toBe(25);
    expect(used(200, 100)).toBe(100);
  });
});
