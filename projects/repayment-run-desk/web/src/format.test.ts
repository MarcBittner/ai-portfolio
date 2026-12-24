import { expect, test } from "vitest";
import { day, millis, money } from "./format";

test("formats money, dates and timings", () => {
  expect(money(7500)).toBe("$75.00");
  expect(day("2026-03-06")).toBe("Fri, Mar 6");
  expect(millis(0.0421)).toBe("0.042 ms");
  expect(millis(18.44)).toBe("18.4 ms");
});
