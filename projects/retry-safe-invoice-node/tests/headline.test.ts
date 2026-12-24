import { describe, expect, it } from "vitest";
import { headline } from "../src/headline.js";

const order = (outcome: string, amount: number) => ({ outcome, amount });
const view = (verdict: "unsafe" | "parked" | "ready", orders: ReturnType<typeof order>[], billedExtra = 0, neverBilled = 0) =>
  ({ verdict, orders, billedExtra, neverBilled });

describe("headline", () => {
  it("counts the parked orders and their money", () => {
    expect(headline(view("parked", [order("once", 480), order("parked", 2100), order("parked", 675)])))
      .toBe("Nothing billed twice or lost. 2 orders ($2,775) wait in the error queue.");
    expect(headline(view("parked", [order("parked", 675)])))
      .toBe("Nothing billed twice or lost. 1 order ($675) waits in the error queue.");
  });
  it("counts orders and invoices instead of assuming six", () => {
    expect(headline(view("ready", [order("once", 1), order("once", 2)]))).toBe("Ready to hand over: 2 orders, 2 invoices.");
  });
  it("names the money at risk", () => {
    expect(headline(view("unsafe", [], 2140, 2775))).toBe("Not safe to hand over: $2,140 billed twice, $2,775 never invoiced.");
  });
});
