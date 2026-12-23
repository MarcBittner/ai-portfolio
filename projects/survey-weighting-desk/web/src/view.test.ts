import { expect, it } from "vitest";
import { pct, shift, warning } from "./view";

it("formats shares and shifts", () => {
  expect(pct(0.4567)).toBe("45.7%");
  expect(shift(0.5, 0.46)).toBe("-4.0 points");
  expect(shift(0.4, 0.42)).toBe("+2.0 points");
});

it("warns only when a target is missed", () => {
  expect(warning(0.001)).toBe("");
  expect(warning(0.031)).toContain("3.1 points");
});
