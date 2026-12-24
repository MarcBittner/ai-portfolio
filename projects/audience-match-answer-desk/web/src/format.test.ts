import { expect, test } from "vitest";
import { matches, percent } from "./format";

test("percent rounds", () => expect(percent(0.875)).toBe("88%"));
test("search matches any field and ignores case", () => {
  expect(matches(" ana ", null, "Ana Cho")).toBe(true);
  expect(matches("zed", "Ana Cho")).toBe(false);
  expect(matches("", null)).toBe(true);
});
