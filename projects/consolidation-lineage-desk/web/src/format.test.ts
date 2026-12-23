import { expect, test } from "vitest";
import { amount, changedKey } from "./format";

test("amounts keep cents and group thousands", () => {
  expect(amount("1234567.5")).toBe("1,234,567.50");
  expect(amount("-20")).toBe("-20.00");
});

test("a changed cell is keyed by month and account", () => {
  expect(changedKey("2026-11", "Software")).toBe("2026-11|Software");
});
