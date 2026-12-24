import { describe, expect, it } from "vitest";
import { changes, FormError, fromForm, needsHand, readingToForm, slug, toForm, usd, waterfall, withoutPilot } from "./logic";
import type { Desk, Pilot, Reading, Review } from "./types";

const pilot: Pilot = {
  id: "a", name: "A", team: "T", unit_name: "people", success_name: "ordered", claim: 100, claim_basis: "", comparison: "random",
  ai: { units: 10, successes: 5, giveaways: 0 }, control: { units: 10, successes: 2, giveaways: 0 }, annual_units: 100,
  value_kind: "orders", orders_per_success: 2, minutes_per_success: 0, hourly_cost: 0, budget_cut: 0, run_cost: 0,
  setup_cost: 0, build_weeks: 1, safety: null, takes_from: null,
};
const review = (...rows: [string, string][]) => ({ pilots: rows.map(([id, decision]) => ({ id, decision })) }) as unknown as Review;

describe("waterfall", () => {
  it("ends on the claim plus every step, on a scale that holds the lowest point", () => {
    const bars = waterfall(100, [{ label: "x", amount: -80 }, { label: "y", amount: -45 }]);
    expect(bars[3].amount).toBe(-25);
    expect(bars[0]).toMatchObject({ left: 20, width: 80 }); // -25 to 100 is the whole width
    expect(bars[2]).toMatchObject({ left: 0, width: 36 });
  });
});

describe("changes", () => {
  it("names moves, arrivals and removals", () => {
    const names = { a: "A", b: "B", c: "C" };
    expect(changes(review(["a", "scale"], ["b", "stop"]), review(["a", "queue"], ["c", "test"]), names))
      .toEqual(["A: Scale now → Next in line", "C is new: Test first", "B was removed"]);
  });
});

describe("the pilot form", () => {
  it("gives back the pilot it was filled from", () => expect(fromForm(toForm(pilot), "a")).toEqual(pilot));
  it("reads 1,200 and refuses words", () => {
    expect(fromForm({ ...toForm(pilot), claim: "$1,200" }, "a").claim).toBe(1200);
    expect(() => fromForm({ ...toForm(pilot), ai_units: "ten" }, "a")).toThrow(FormError);
    expect(() => fromForm({ ...toForm(pilot), control_units: "" }, "a")).toThrow("People without the tool is empty.");
  });
  it("drops a number an earlier reading gave and this one does not, and keeps what was typed", () => {
    const r = { value_kind: "orders", fields: {} } as unknown as Reading;
    const form = readingToForm(r, { ai_units: "2000", run_cost: "500" }, ["ai_units"]);
    expect([form.ai_units, form.run_cost]).toEqual([undefined, "500"]);
  });
  it("drops a comparison the new reading no longer finds", () => {
    const r = { value_kind: "orders", fields: { ai_units: { value: 7 } } } as unknown as Reading;
    expect(readingToForm(r, { name: "A", comparison: "random" })).toMatchObject({ name: "A", ai_units: "7", comparison: "none" });
  });
});

it("cuts the link when the upstream pilot is removed", () => {
  const desk = { pilots: [pilot, { ...pilot, id: "b", takes_from: "a" }] } as unknown as Desk;
  expect(withoutPilot(desk, "a").pilots).toEqual([{ ...pilot, id: "b", takes_from: null }]);
});

it("rounds like the server", () => {
  expect([usd(999_600), usd(9_949), usd(9_950), usd(-41_200), usd(0)]).toEqual(["$1.0M", "$9,949", "$10K", "-$41K", "$0"]);
});

it("opens the form when the note leaves something out", () => {
  expect(needsHand(toForm(pilot))).toBe(false);
  expect([needsHand({ ...toForm(pilot), team: " " }), needsHand({})]).toEqual([true, true]);
});

it("makes a free id", () => expect([slug("Win-back!", ["win-back"]), slug("???", [])]).toEqual(["win-back-2", "pilot"]));
