import { expect, it } from "vitest";
import { canAnnounce, Commitment, worstFirst } from "./logic";

const row = (status: Commitment["status"], due_week: number, original_due: number | null = null) =>
  ({ status, due_week, original_due }) as Commitment;

it("lists misses first, then the earliest date", () => {
  const sorted = worstFirst([row("On track", 5), row("Will miss", 10), row("Will miss", 8), row("At risk", 4)]);
  expect(sorted.map((r) => r.due_week)).toEqual([8, 10, 4, 5]);
});

it("offers a notice only when a date moves", () => {
  expect(canAnnounce(row("On track", 5))).toBe(false);
  expect(canAnnounce(row("On track", 5, 4))).toBe(true);
  expect(canAnnounce(row("Will miss", 5))).toBe(true);
});
