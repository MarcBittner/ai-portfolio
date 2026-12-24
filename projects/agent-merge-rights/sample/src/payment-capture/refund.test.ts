import { describe, expect, it } from "vitest";
import type { Payment } from "./capture";
import { refund, spokenCard } from "./refund";

const T0 = 1_700_000_000_000;
const paid: Payment = { id: "p1", amountCents: 2_500, capturedCents: 2_500, state: "captured", authorisedAt: T0 };

describe("refunds", () => {
  it("give money back", () => {
    expect(refund(paid, 1_000, 0, T0 + 1_000)).toEqual({ paymentId: "p1", amountCents: 1_000, needsSecondPerson: false });
  });

  it("never give more back than was paid", () => {
    expect(() => refund(paid, 9_000, 0, T0 + 1_000)).toThrow("More than can be refunded");
  });

  it("read only the last four digits", () => {
    expect(spokenCard("4111111111111234")).toBe("the card ending in 1 2 3 4");
  });
});
