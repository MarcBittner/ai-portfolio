import { expect, it } from "vitest";
import { readClear } from "./jobs";

it("reads an answer that names one job", () => {
  expect(readClear("Sell tickets for our spring concert")).toBe("date");
  expect(readClear("We want steady calls all year")).toBe("steady");
  expect(readClear("Tell people we moved to Main Street")).toBe("news");
});

it("leaves an answer that names no job, or two, for a closer read", () => {
  expect(readClear("Get our name out")).toBeNull();
  expect(readClear("We moved, and we need steady calls")).toBeNull();
  expect(readClear("")).toBeNull();
  expect(readClear("Our remodelers need work")).toBeNull();
});
