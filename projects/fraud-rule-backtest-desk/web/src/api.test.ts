import { expect, test } from "vitest";
import { errorText } from "./api";

test("validation errors name the field", () => {
  expect(errorText({ detail: [{ loc: ["body", "rule", "min_count"], msg: "too small" }] }, 422)).toBe("min_count: too small");
  expect(errorText({ detail: "No such case" }, 404)).toBe("No such case");
  expect(errorText(null, 500)).toContain("500");
});
