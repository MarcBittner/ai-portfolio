import { describe, expect, it } from "vitest";
import { percent, waiting } from "./model";

describe("model", () => {
  it("shows waiting time", () => {
    expect(waiting(12)).toBe("12 min");
    expect(waiting(240)).toBe("4 h 0 min");
  });
  it("shows a score as a percentage", () => {
    expect(percent(0.825)).toBe("83%");
  });
});
