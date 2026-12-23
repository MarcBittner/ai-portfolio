import { describe, expect, it } from "vitest";
import { chooser, show } from "./logic";

const step = { tool: "t", refused: null, output: {} };

describe("trace text", () => {
  it("says who chose each step", () => {
    expect(chooser({ ...step, chosen_by: "model" })).toBe("model");
    expect(chooser({ ...step, chosen_by: "runtime" })).toBe("runtime default");
    expect(chooser({ ...step, chosen_by: "you" })).toBe("approved by you");
  });
  it("flattens tool output", () => {
    expect(show({ days_of_supply: 8, lines: [{ drug: "a", units: 2 }] })).toBe("days of supply: 8 · lines: a 2");
  });
});
