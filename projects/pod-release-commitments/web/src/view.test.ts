import { expect, test } from "vitest";
import { percent, standing } from "./view";

test("standing follows the chance of shipping on time", () => {
  expect([0.9, 0.85, 0.6, 0.2].map(standing)).toEqual(["On track", "On track", "At risk", "Will miss"]);
  expect(percent(0.256)).toBe("26%");
});
