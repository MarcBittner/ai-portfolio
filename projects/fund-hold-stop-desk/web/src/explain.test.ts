import { describe, expect, it } from "vitest";
import { readTables } from "./csv";
import { decide, priceOfPromise, thinnest, waysOut } from "./engine";
import { ceoNote, money, priceLine, reason, totals } from "./explain";
import { SAMPLE, SETTINGS } from "./sample";
import type { Data, Locks } from "./types";

const read = readTables(SAMPLE, SETTINGS);
if (!read.ok) throw new Error(JSON.stringify(read.errors));
const sample = read.data;
const calls = (d: Data, locks: Locks = {}) => Object.fromEntries(decide(d, locks).calls.map((c) => [c.name, c.call]));
const why = (d: Data, name: string, locks: Locks = {}) => {
  const c = decide(d, locks);
  return reason(d, c, c.calls.find((x) => x.name === name)!);
};
const team = (d: Data, name: string, engineers: number): Data => ({ ...d, teams: d.teams.map((t) => (t.name === name ? { ...t, engineers } : t)) });

it("writes money the way a board paper does", () => {
  expect([0, 950, 21000, 371615, 1386929, -58716].map(money)).toEqual(["$0", "$950", "$21k", "$372k", "$1.39M", "-$59k"]);
});

describe("the sample company", () => {
  it("fixes the database first, then does what the CEO asked for", () => {
    expect(calls(sample)).toEqual({
      "Instant offers for brokers": "next", "Daily payment file controls": "fund", "Read copy for the core database": "fund",
      "Split the core database by domain": "other", "Automated releases with rollback": "hold", "Second bank data provider": "fund",
      "Rewrite the underwriting screen": "stop", "Renewal offers in the customer portal": "fund", "AI bank statement reader": "fund",
      "AI call assistant for sales": "stop", "AI coding assistant for all engineers": "stop", "New data warehouse": "stop",
    });
    expect(why(sample, "Instant offers for brokers")).toContain("Waits for Read copy for the core database");
    expect(why(sample, "Read copy for the core database")).toContain("Opens the way for Instant offers for brokers");
    expect(why(sample, "Automated releases with rollback")).toBe(
      "Only pays if it is done this quarter, but Platform has 3.9 weeks left of the 10 it needs and Applications has 3.2 weeks left of the 5 it needs.");
  });

  it("stops the bank statement reader when the tool makes more mistakes", () => {
    const d = { ...sample, pilots: sample.pilots.map((p) => (p.work === "AI bank statement reader" ? { ...p, withTool: { ...p.withTool, errors: 40 } } : p)) };
    expect(calls(d)["AI bank statement reader"]).toBe("stop");
    expect(why(d, "AI bank statement reader")).toMatch(/pilot does not prove a saving/i);
  });

  it("breaks when Platform loses two engineers, and a move from another team mends it", () => {
    expect(thinnest(sample, {})).toBe("Platform");
    const d = team(sample, "Platform", 3), c = decide(d, {});
    expect(c.plan.ok).toBe(false);
    expect(c.calls.find((x) => x.name === "Daily payment file controls")!.call).toBe("nofit");
    const [first] = waysOut(d, {});
    expect(first.label).toBe("Move 1 engineer from Data and AI to Platform");
    expect(decide(first.data, first.locks).plan.ok).toBe(true);
    expect(ceoNote(d, c)).toContain("does not fit");
  });

  it("shows the same worth after a way out is taken as when it was offered, and keeps the contract's cost", () => {
    const d = team(sample, "Platform", 3), ways = waysOut(d, {});
    for (const w of ways) expect(decide(w.data, w.locks).shown.value).toBeCloseTo(w.value, 4);
    const hire = ways.find((w) => w.label === "Add 1 engineer on contract to Platform")!;
    // One engineer for two quarters: 2 x 11 weeks x $4,200 = $92,400.
    expect(hire.data.settings.contract).toBe(92400);
    expect(ceoNote(hire.data, decide(hire.data, hire.locks))).toContain("$92k for contract engineers");
    expect(ceoNote(sample, decide(sample, {}))).not.toContain("contract");
  });

  it("gives a total that is the sum of the weeks shown for each team", () => {
    const c = decide(sample, {});
    // 27.9 + 41.2 + 27 + 33.4, each rounded down as the table shows them.
    expect(totals(sample, c).have).toBeCloseTo(129.5, 6);
    expect(ceoNote(sample, c)).toContain("the teams have 129.5.");
  });

  it("puts a price on releasing automation first", () => {
    const p = priceOfPromise(sample, {}, "Automated releases with rollback");
    expect(p.ok && p.moves.map((m) => m.name)).toContain("Instant offers for brokers");
  });
});

it("writes a note with every piece of work, its call and the price of a yes", () => {
  const note = ceoNote(sample, decide(sample, {}));
  for (const w of sample.work) expect(note).toContain(w.name);
  expect(note).toMatch(/FUND THIS QUARTER[\s\S]*FUND NEXT QUARTER[\s\S]*HOLD[\s\S]*STOP/);
  expect(note).toContain("Read copy for the core database has to be finished first");
  expect(note).not.toMatch(/undefined|NaN|null/);
});

it("never shows a team that is just short as if it had enough", () => {
  // Platform with 3 engineers has 33 - 16 - 11.05 = 5.95 weeks and spends 4: 1.95 left, 2 needed.
  expect(why(team(sample, "Platform", 3), "Second bank data provider")).toContain("Platform has 1.9 weeks left of the 2 it needs");
});

it("does not give a price as exact when the search was cut off", () => {
  const p = { ok: true as const, cost: 21000, moves: [{ name: "A", from: "none" as const, to: "now" as const }] };
  const c = decide(sample, {});
  expect(priceLine(sample, c, "A", { ...p, exact: true })).toContain("costs $21k over");
  expect(priceLine(sample, c, "A", { ...p, exact: false })).toContain("costs roughly $21k over");
});
