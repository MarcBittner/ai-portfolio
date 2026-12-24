import { expect, it } from "vitest";
import { dayFromInput, minutes } from "./dates";

it("does not read the half-typed year 0002 as 1902", () => {
  expect(dayFromInput("0002-12-10")).toBeNull();
  expect(minutes("2026-02-30 09:00")).toBeNull();
  expect(minutes("02/11/2026 09:00")).toBe(minutes("2026-11-02 09:00"));
});
