import { expect, test } from "vitest";
import { clock } from "./view";

test("clock wording follows status and days left", () => {
  expect(clock("open", -1)).toEqual({ text: "Overdue by 1 day", tone: "bad" });
  expect(clock("open", 0).text).toBe("Due today");
  expect(clock("open", 2).text).toBe("2 days left");
  expect(clock("denied", -2).text).toBe("Decided late");
});
