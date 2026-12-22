import { expect, it } from "vitest";
import { addDays, clock, money } from "./view";

it("formats money, days and times", () => {
  expect(money(950000)).toBe("$9,500");
  expect(money(5725)).toBe("$57.25");
  expect(addDays("2026-02-28", 1)).toBe("2026-03-01");
  expect(clock("2026-01-02T13:30:00")).toBe("1:30 pm");
});
