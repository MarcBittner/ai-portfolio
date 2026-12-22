import { describe, expect, it } from "vitest";
import { hours, percent, signed } from "./format";

describe("format", () => {
  it("shows minutes as hours and minutes", () => expect(hours(405)).toBe("6 h 45 min"));
  it("handles an empty night", () => expect(percent(0, 0)).toBe(0));
  it("signs a change", () => expect([signed(15), signed(-15), signed(0)]).toEqual(["+15", "-15", "0"]));
});
