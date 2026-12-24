import { expect, test } from "vitest";
import type { Bench, Rung, Spread } from "./api";
import { askedIndex, gb, million, reasons, spreadStory } from "./view";

const even: Spread = { rows: Array(60).fill(100), hot: 0, skew: 1, value: "1", value_rows: 5 };
const hot: Spread = { rows: [...Array(59).fill(100), 1100], hot: 59, skew: 9.4, value: "-1", value_rows: 1000 };

test("names the value that fills a distribution", () => {
  // 1,100 of 7,000 rows.
  expect(spreadStory(hot, "customer_key").text).toBe("Distribution 60 holds 15.7% of the rows, 9.4× an even share. One value fills it: customer_key = -1, 1,000 rows.");
  expect(spreadStory(even, "x").hot).toBe(false);
  expect(spreadStory({ ...hot, value_rows: 20 }, "day").text).toMatch(/No single value/);
});

test("says what a rebuild helps and what it hurts", () => {
  const rung = (weeks: number[], design: string): Rung => ({
    cost: 0, copying: 0, changed: ["t"], designs: { t: design }, tables: { t: even }, script: "",
    queries: weeks.map((week, index) => ({ index, read: 0, moved: 0, cost: 0, week, steps: [] })),
  });
  const bench: Bench = { tables: { t: hot }, options: {}, problems: {}, rungs: [{ ...rung([50, 1], "HASH(a)"), changed: [] }, rung([10, 4], "HASH(b)")] };
  const text = reasons(bench, bench.rungs[1], [{ name: "Sales", runs: 1, sql: "" }, { name: "Refill", runs: 1, sql: "" }]);
  expect(text[0]).toMatch(/HASH\(a\) becomes HASH\(b\).*9.4× to 1.0×/);
  expect(text[1]).toMatch(/"Sales": 40.0 GB less/);
  expect(text[2]).toMatch(/"Refill": 3.00 GB more/);
});

test("a removed query does not lend its numbers to the next one", () => {
  const [a, b, c] = ["a", "b", "c"].map((name) => ({ name, runs: 1, sql: "" }));
  expect([0, 1].map((i) => askedIndex([a, b, c], [a, c], i))).toEqual([0, 2]);
  expect(askedIndex([a, b], [a, { ...b, runs: 2 }], 1)).toBe(1);
  expect(askedIndex([a], [a, b], 1)).toBe(-1);
});

test("numbers stay short", () => {
  expect([gb(1342.2), gb(26.44), gb(0.001), gb(0), million(150_000_000), million(4000)]).toEqual(["1,342", "26.4", "under 0.01", "0.00", "150 M", "4,000"]);
});
