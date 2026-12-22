import { expect, test } from "vitest";
import { cutoverStatus } from "./words";

test("cutover status says what blocks it", () => {
  expect(cutoverStatus({ open: 1, routedToNew: false })).toBe("Cutover blocked: 1 difference still open.");
  expect(cutoverStatus({ open: 0, routedToNew: true })).toContain("new Spring Boot service");
});
