import { describe, expect, it } from "vitest";
import { importEntry } from "../importers/index.js";
import { ALL_RULES, DRAFT_RULES } from "../importers/types.js";

// Two small files, one for each of the two things the public page says about a deposit account.
const file = (pay: number, shop: number, types: [string, string] = ["DIRECTDEPOSIT", "POSDEBIT"]) => ({
  person: "A", format: "fdx" as const, fetched_at: "2026-12-15",
  payload: {
    accounts: [{ depositAccount: { accountId: "d1", accountType: "CHECKING", balanceType: "ASSET", accountNumberDisplay: "...1111", currentBalance: 10 } }],
    transactions: [
      { depositTransaction: { accountId: "d1", transactionId: "1", postedTimestamp: "2026-12-01T00:00:00Z", status: "POSTED", transactionType: types[0], description: "PAY", amount: pay } },
      { depositTransaction: { accountId: "d1", transactionId: "2", postedTimestamp: "2026-12-02T00:00:00Z", status: "POSTED", transactionType: types[1], description: "SHOP", amount: shop } },
    ],
  },
});
const directions = (r: ReturnType<typeof importEntry>) => r.records.map((x) => [x.text, x.direction, x.cents]);

describe("which way the money went", () => {
  it("reads the example of the page: a debit is negative", () => {
    expect(directions(importEntry(file(51.74, -200), ALL_RULES))).toEqual([["PAY", "in", 5174], ["SHOP", "out", 20000]]);
  });
  it("reads the text of the page: a debit is positive", () => {
    expect(directions(importEntry(file(-51.74, 200), ALL_RULES))).toEqual([["PAY", "in", 5174], ["SHOP", "out", 20000]]);
  });
  it("shows that the first importer reads one of the two backwards", () => {
    expect(directions(importEntry(file(-51.74, 200), DRAFT_RULES))).toEqual([["PAY", "out", 5174], ["SHOP", "in", 20000]]);
  });
  it("refuses an account without evidence, and says why", () => {
    const r = importEntry(file(51.74, -200, ["ADJUSTMENT", "CHECK"]), ALL_RULES);
    expect(r.records).toEqual([]);
    expect(r.accounts).toEqual([]);
    expect(r.problems.join()).toMatch(/no record shows which sign means money out/);
    expect(r.counts).toEqual({ used: 0, joined: 0, dropped: 2, not_understood: 0 });
  });
  it("refuses an account whose evidence disagrees with itself", () => {
    const r = importEntry(file(-51.74, -200), ALL_RULES);
    expect(r.records).toEqual([]);
    expect(r.problems.join()).toMatch(/1 record says minus is money out, 1 says plus/);
  });
});
