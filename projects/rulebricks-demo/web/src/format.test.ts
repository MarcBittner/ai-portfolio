import { describe, expect, it } from "vitest";
import { cell, money, outcomeText, range, signedMoney } from "./format";

describe("format", () => {
  it("formats money", () => {
    expect(money(1234.5)).toBe("$1,234.50");
    expect(money(1000, true)).toBe("$1,000");
  });

  it("signs deltas", () => {
    expect(signedMoney(12.5)).toBe("+$12.50");
    expect(signedMoney(-3)).toBe("-$3.00");
    expect(signedMoney(0)).toBe("$0.00");
  });

  it("describes ranges", () => {
    expect(range(0, 500)).toBe("under $500");
    expect(range(500, 1000)).toBe("$500 to $1,000");
    expect(range(1000, null)).toBe("$1,000 and over");
    expect(range(0, null)).toBe("any total");
  });

  it("collapses a full domain to any", () => {
    expect(cell(["a", "b"], ["a", "b"])).toBe("any");
    expect(cell(["a"], ["a", "b"])).toBe("a");
  });

  it("writes outcomes", () => {
    expect(outcomeText(10, false)).toBe("10%");
    expect(outcomeText(15, true)).toBe("15%, approval needed");
  });
});
