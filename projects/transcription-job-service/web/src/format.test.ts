import { expect, test } from "vitest";
import { money, perMediaHour, seconds } from "./format";

test("formats timings and cost per media hour", () => {
  expect(seconds(0)).toBe("-");
  expect(seconds(3.25)).toBe("3.3 s");
  expect(perMediaHour(0.3, 600)).toBe(money(0.03));
  expect(perMediaHour(1, 0)).toBe("-");
});
