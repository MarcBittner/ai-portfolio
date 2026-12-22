import { describe, expect, it } from "vitest";
import { bottleneck, waited } from "./view";

describe("view", () => {
  it("shows short waits in hours and long ones in days", () => {
    expect(waited(0.2)).toBe("under 1 h");
    expect(waited(30.4)).toBe("30 h");
    expect(waited(60)).toBe("2.5 days");
  });
  it("names the slower stage", () => {
    expect(bottleneck(10, 25)).toContain("telling");
    expect(bottleneck(30, 5)).toContain("sign off");
  });
});
