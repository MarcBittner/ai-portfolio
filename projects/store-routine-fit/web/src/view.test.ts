import { describe, expect, it } from "vitest";
import type { Evaluation, Option, Value } from "./types";
import { barLabel, breaks, clock, money, newStep, range, totals } from "./view";

const value = (net: number, orders: number, before: number, after: number) =>
  ({ net, orders, short_before: before, short_after: after }) as Value;
const option = (id: string, passes: boolean, hours: number, v: Value) => ({ id, passes, extra_hours: hours, value: v }) as Option;
const evaluation = (options: Option[]) => ({ options, days: [], bad: [] }) as unknown as Evaluation;

const evals = {
  A: evaluation([option("as_is", true, 0, value(500, 300, 6, 2))]),
  B: evaluation([option("as_is", false, 0, value(900, 100, 6, 2)), option("add_shift", true, 28, value(200, 100, 6, 2))]),
};

describe("totals", () => {
  it("weighs the short ship rate by orders and leaves held stores at today's rate", () => {
    const t = totals(["A", "B"], evals, { A: "as_is", B: "hold" });
    expect(t).toMatchObject({ net: 500, hours: 0, live: 1, failing: 0, before: 6 });
    expect(t.after).toBe(3); // (300 x 2 + 100 x 6) / 400
  });
  it("earns nothing on a pick that does not fit", () => {
    expect(totals(["A", "B"], evals, { A: "hold", B: "as_is" })).toMatchObject({ net: 0, live: 1, failing: 1, after: 6 });
  });
  it("adds the hours a fix costs", () => {
    expect(totals(["A", "B"], evals, { A: "as_is", B: "add_shift" })).toMatchObject({ net: 700, hours: 28, after: 2 });
  });
});

it("says what is skipped before what might be", () => {
  const e = { days: [{ breaks_at: ["Count"] }, { breaks_at: ["Count"] }], bad: [{ text: "x", breaks_at: ["y"] }] };
  expect(breaks(e as unknown as Evaluation)).toBe("Skips: Count");
});

it("reads slots as times and money", () => {
  expect([clock(0), clock(21), money(-1234.4)]).toEqual(["05:00", "10:15", "-$1,234"]);
});

it("labels only bars with room and frames the day on full hours", () => {
  expect(barLabel("pick_am", "", 8)).toBe("Orders 1");
  expect(barLabel("pick_am", "", 3)).toBe("");
  expect(range([{ start: 13, end: 40 }], 60)).toEqual([12, 64]);
});

it("gives an added step a free id", () => {
  const first = newStep([]);
  expect(newStep([first]).id).toBe("own_2");
});
