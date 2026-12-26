import { expect, it } from "vitest";
import { body, day, DEFAULTS, monthMarks, pct, same, usd, weekState } from "./view";

it("writes money, chances and days", () => {
  expect([usd(1_634_945), usd(999_600), usd(802_344), usd(12)]).toEqual(["$1.63m", "$1.00m", "$802k", "$12"]);
  expect([pct(0.619), pct(0.004), pct(0.999), pct(1), pct(0)]).toEqual(["62%", "under 1%", "over 99%", "100%", "0%"]);
  expect(day("2027-01-31")).toBe("31 Jan 2027");
});

it("tells weeks inside the window from those outside and ahead", () => {
  const w = (i: number) => weekState("2026-02-01", i, "2026-04-01", "2026-12-31", "2026-11-16");
  expect([w(0), w(7), w(8), w(41), w(42), w(48)]).toEqual(["out", "out", "past", "past", "ahead", "out"]);
});

it("names each month once, where it starts", () => {
  expect(monthMarks("2026-02-01", 10)).toEqual([{ week: 0, name: "Feb" }, { week: 4, name: "Mar" }, { week: 9, name: "Apr" }]);
});

it("knows the best plan whatever the order of the fixes", () => {
  const p = { start: "a", end: "b", fixes: ["X", "Y"] } as never;
  expect(same({ start: "a", end: "b", fixes: ["Y", "X"] }, p)).toBe(true);
  expect(same({ start: "a", end: "b", fixes: ["X"] }, p)).toBe(false);
});

it("asks for a number instead of sending an empty field", () => {
  expect(body({ ...DEFAULTS, budget: "" })).toEqual({ error: "Engineering days you have must be a number from 0 to 1,000" });
  expect(body({ ...DEFAULTS, budget: "1001" })).toHaveProperty("error");
  expect(body({ ...DEFAULTS, largest_sample: "2" })).toEqual({ error: "Largest sample must be a whole number from 5 to 200" });
  expect(body({ ...DEFAULTS, longest_gap: "2.5" })).toEqual({ error: "Longest gap must be a whole number from 0 to 365" });
  expect(body({ ...DEFAULTS, start: "" })).toEqual({ error: "Planned start needs a full date" });
  expect(body({ ...DEFAULTS, days: { "CHG-1": "-1" } })).toHaveProperty("error");
  expect(body(DEFAULTS)).toMatchObject({ ok: { budget: 14, days: {} } });
});
