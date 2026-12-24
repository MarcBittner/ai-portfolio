import { describe, expect, it, vi } from "vitest";
import { authorise, capture, feeCents, openPayment, passesCheckDigit } from "./capture";

const T0 = 1_700_000_000_000;
const bank = () => ({ authorise: vi.fn(() => true), capture: vi.fn(() => true), release: vi.fn() });

describe("payment by phone", () => {
  it("opens a payment", () => {
    expect(openPayment("p1", 2_500).state).toBe("open");
    expect(() => openPayment("p1", 10)).toThrow();
  });

  it("authorises, then captures", () => {
    const authorised = authorise(openPayment("p1", 2_500), T0, bank());
    expect(authorised.state).toBe("authorised");
    expect(capture(authorised, 2_500, T0 + 1_000, bank()).state).toBe("captured");
  });

  it("asks the bank", () => {
    const declining = { ...bank(), authorise: vi.fn(() => false) };
    expect(authorise(openPayment("p1", 2_500), T0, declining).state).toBe("declined");
  });

  it("takes a fee", () => {
    expect(feeCents(2_500)).toBeGreaterThan(0);
  });

  it("checks the card number", () => {
    expect(passesCheckDigit("4111111111111111")).toBe(true);
    expect(passesCheckDigit("4111111111111112")).toBe(false);
  });
});
