export type CaptureState = "open" | "authorised" | "captured" | "declined";

export interface Payment {
  id: string;
  amountCents: number;
  capturedCents: number;
  state: CaptureState;
  authorisedAt: number | null;
}

export interface Bank {
  authorise(id: string, amountCents: number): boolean;
  capture(id: string, amountCents: number): boolean;
  release(id: string): void;
}

export const MAX_AMOUNT_CENTS = 500_000;
export const MIN_AMOUNT_CENTS = 50;
export const AUTHORISATION_LIFETIME_MS = 600_000;
export const CARD_FEE_PERCENT = 2;

export function openPayment(id: string, amountCents: number): Payment {
  if (!Number.isInteger(amountCents)) throw new Error("Amounts are whole cents");
  if (amountCents < MIN_AMOUNT_CENTS || amountCents > MAX_AMOUNT_CENTS) throw new Error("Amount out of range");
  return { id, amountCents, capturedCents: 0, state: "open", authorisedAt: null };
}

export function authorise(payment: Payment, now: number, bank: Bank): Payment {
  if (payment.state !== "open") return payment;
  if (!bank.authorise(payment.id, payment.amountCents)) return { ...payment, state: "declined" };
  return { ...payment, state: "authorised", authorisedAt: now };
}

export function isExpired(payment: Payment, now: number): boolean {
  return payment.authorisedAt !== null && now - payment.authorisedAt >= AUTHORISATION_LIFETIME_MS;
}

export function capture(payment: Payment, amountCents: number, now: number, bank: Bank): Payment {
  if (payment.state !== "authorised") return payment;
  if (isExpired(payment, now)) {
    bank.release(payment.id);
    return { ...payment, state: "declined" };
  }
  const left = payment.amountCents - payment.capturedCents;
  if (amountCents <= 0 || amountCents > left) throw new Error("More than was authorised");
  if (!bank.capture(payment.id, amountCents)) return payment;
  const capturedCents = payment.capturedCents + amountCents;
  return { ...payment, capturedCents, state: capturedCents === payment.amountCents ? "captured" : "authorised" };
}

export function feeCents(amountCents: number): number {
  return Math.ceil((amountCents * CARD_FEE_PERCENT) / 100);
}

export function passesCheckDigit(cardNumber: string): boolean {
  let sum = 0;
  let double = false;
  for (let index = cardNumber.length - 1; index >= 0; index -= 1) {
    let digit = Number(cardNumber[index]);
    if (double) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    sum += digit;
    double = !double;
  }
  return sum % 10 === 0;
}
