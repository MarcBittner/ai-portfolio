import type { Payment } from "./capture";

export interface Refund {
  paymentId: string;
  amountCents: number;
  needsSecondPerson: boolean;
}

export const REFUND_WINDOW_DAYS = 90;
export const SECOND_PERSON_FROM_CENTS = 20_000;
const DAY_MS = 86_400_000;

export function refundable(payment: Payment, alreadyRefundedCents: number, now: number): number {
  if (payment.authorisedAt === null) return 0;
  if (now - payment.authorisedAt > REFUND_WINDOW_DAYS * DAY_MS) return 0;
  return payment.capturedCents - alreadyRefundedCents;
}

export function refund(payment: Payment, amountCents: number, alreadyRefundedCents: number, now: number): Refund {
  if (amountCents <= 0) throw new Error("Nothing to refund");
  if (amountCents > refundable(payment, alreadyRefundedCents, now)) throw new Error("More than can be refunded");
  return { paymentId: payment.id, amountCents, needsSecondPerson: amountCents >= SECOND_PERSON_FROM_CENTS };
}

/** Never read a card number back to the caller. */
export function spokenCard(cardNumber: string): string {
  return `the card ending in ${cardNumber.slice(-4).split("").join(" ")}`;
}
