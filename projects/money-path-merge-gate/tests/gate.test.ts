import { describe, expect, it } from "vitest";
import { match, priceTime, type Resting } from "../src/engine/book.js";
import { CHANGES, runGate } from "../src/engine/gate.js";
import { equity, liquidationPrice, MAINTENANCE, markPrice } from "../src/engine/perp.js";
import { allOn, place, quote } from "../src/engine/ticket.js";

const book: Resting[] = [
  { id: "late-big", side: "sell", price: 101, size: 5, seq: 2 },
  { id: "early", side: "sell", price: 101, size: 1, seq: 1 },
  { id: "cheap", side: "sell", price: 100, size: 1, seq: 3 },
];

describe("book", () => {
  it("fills best price first, then oldest, with a partial fill", () => {
    const r = match(book, "buy", 3, null, priceTime);
    expect(r.fills.map((f) => [f.makerId, f.size])).toEqual([["cheap", 1], ["early", 1], ["late-big", 1]]);
  });
  it("stops at the limit price", () => {
    expect(match(book, "buy", 3, 100).unfilled).toBe(2);
  });
});

describe("perp", () => {
  it("takes the median of oracle, book mid and last trade as mark", () => {
    expect(markPrice({ oracle: 100, bid: 99, ask: 101, last: 50 })).toBe(100);
  });
  it.each([true, false])("puts equity at maintenance on the liquidation price (long=%s)", (long) => {
    const price = liquidationPrice(long, 100, 2, 20);
    expect(equity({ trader: "a", long, size: 2, entry: 100, margin: 20 }, price)).toBeCloseTo(2 * price * MAINTENANCE);
  });
});

describe("gate", () => {
  const verdicts = Object.fromEntries(CHANGES.map((c) => [c.id, runGate(c)]));
  it("gives each change its verdict", () => {
    expect(Object.fromEntries(Object.entries(verdicts).map(([k, v]) => [k, v.verdict]))).toEqual({
      c1: "blocked", c2: "blocked", c3: "blocked", c4: "blocked", c5: "two-reviewers", c6: "one-reviewer", c7: "auto-merge",
    });
  });
  it.each([
    ["c1", "Liquidated while healthy at mark price"],
    ["c2", "Fills that jumped the queue at one price"],
    ["c3", "Duplicate orders accepted"],
    ["c4", "Fees charged"],
    ["c5", "Funding paid"],
  ])("%s changes %s", (id, label) => {
    expect(verdicts[id]!.findings.find((f) => f.label === label)!.differs).toBe(true);
  });
});

describe("ticket and kill switches", () => {
  const input = { market: "BTC-PERP", side: "buy" as const, dollars: 1000, leverage: 20 };
  it("shows a liquidation price below a long entry", () => {
    const q = quote(input);
    expect(q.liquidation!).toBeLessThan(q.average);
  });
  it("has no liquidation price on a prediction market", () => {
    expect(quote({ ...input, market: "RATE-CUT-YES", leverage: 1 }).liquidation).toBeNull();
  });
  it("refuses leverage while liquidations are paused and everything while intake is off", () => {
    expect(place(input, { ...allOn(), liquidation: false }).accepted).toBe(false);
    expect(place({ ...input, leverage: 1 }, { ...allOn(), liquidation: false }).accepted).toBe(true);
    expect(place({ ...input, leverage: 1 }, { ...allOn(), intake: false }).accepted).toBe(false);
  });
  it("rejects bad input", () => {
    expect(() => quote({ ...input, leverage: 500 })).toThrow();
    expect(() => quote({ ...input, dollars: -1 })).toThrow();
  });
});
