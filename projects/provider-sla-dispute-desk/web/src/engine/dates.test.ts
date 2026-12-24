import { expect, it } from "vitest";
import { usableDate } from "./calendar";

it("takes only dates the review can count with", () => {
  expect(usableDate("2026-12-14")).toBe(true);
  for (const bad of ["", "0002-12-14", "12026-12-14", "275760-01-01", "2026-02-30", "tomorrow", null, 7]) expect(usableDate(bad)).toBe(false);
});
