import { expect, test } from "vitest";
import { outcome } from "./view";

test("outcome names the first bad delivery", () => {
  expect(outcome(1, 7)).toContain("delivery 7");
  expect(outcome(0, null)).toBe("All checks pass on this capture");
});
