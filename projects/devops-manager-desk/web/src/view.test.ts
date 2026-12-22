import { expect, test } from "vitest";
import { firstName, signed } from "./view";

test("cost change keeps its sign", () => {
  expect(signed(25)).toBe("+25%");
  expect(signed(-8)).toBe("-8%");
});

test("an unowned action says so", () => {
  expect(firstName([{ id: "a", name: "Ana Diaz" }], "a")).toBe("Ana");
  expect(firstName([], null)).toBe("No owner");
});
