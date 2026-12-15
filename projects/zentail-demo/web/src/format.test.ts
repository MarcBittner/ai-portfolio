import { describe, expect, it } from "vitest";
import { describeIssues, money, ms, toCents } from "./format";

describe("format", () => {
  it("formats cents as dollars", () => {
    expect(money(4900)).toBe("$49.00");
    expect(money(null)).toBe("-");
  });
  it("parses dollars to cents without float drift", () => {
    expect(toCents("49.90")).toBe(4990);
    expect(toCents("0.29")).toBe(29);
  });
  it("formats durations", () => {
    expect(ms(420)).toBe("420 ms");
    expect(ms(2500)).toBe("2.5 s");
  });
  it("joins issue messages", () => {
    expect(describeIssues([{ field: "a", message: "x" }, { field: "b", message: "y" }])).toBe("x; y");
    expect(describeIssues(null)).toBe("");
  });
});
