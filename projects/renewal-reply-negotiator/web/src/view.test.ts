import { describe, expect, it } from "vitest";
import type { Account } from "./types";
import { tryLabel, fromHash, mark, money, overAsk, overpromise, terms, wants } from "./view";

const offer = { id: 1, rung: 1, discount_bp: 0, years: 1, prepay: false, seats: 40 };
const a = {
  lang: "en",
  on_table: offer,
  draft: { ...offer, id: 2, rung: 2, discount_bp: 800, prepay: true, seats: 26, text: "Hello" },
  reading: { discount_bp: 3000, seats: 20, price_objection: true, person: null },
} as unknown as Account;

describe("negotiation view", () => {
  it("marks the step on the table and the step in the draft", () =>
    expect([0, 1, 2, 3].map((i) => mark(a, i))).toEqual(["", "offered", "draft", ""]));
  it("offers the overpromise only when the customer wants more than the draft gives", () => {
    expect(overAsk(a)).toBe(3000);
    expect(overpromise(a, 3000)).toContain("30% discount");
    expect(tryLabel(3000)).toBe("Try to send it with 30% off");
    expect(overAsk({ ...a, reading: { ...a.reading!, discount_bp: 800 } })).toBeNull();
    expect(overAsk({ ...a, draft: null })).toBeNull();
  });
  it("finds the account in the address and falls back to the first", () =>
    expect(["#account-3", "", "#x"].map(fromHash)).toEqual([3, 1, 1]));
  it("puts terms and requests in words", () => {
    expect(terms(a.draft!)).toBe("26 seats, 8% off, 1 year, paid up front");
    expect(terms({ ...a.on_table, rung: 0 })).toBe("40 seats, 5% rise, 1 year");
    expect(wants(a.reading!)).toBe("30% off, 20 seats");
    expect(money(1148160)).toBe("$11,481.60");
  });
});
