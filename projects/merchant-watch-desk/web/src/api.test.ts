import { expect, test } from "vitest";
import { pct } from "./api";

test("rates print as percentages", () => {
  expect(pct(0.125)).toBe("12.5%");
});
