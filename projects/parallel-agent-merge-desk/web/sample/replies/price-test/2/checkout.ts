import { COUPONS, CREDITS } from "./discounts";
import { COST, quote } from "./price";
import type { Order, Visitor } from "./types";

// Opened before sign-in, while the visitor looks at the price.
export function startOrder(who: Visitor, extras: Order = {}): Order {
  return { ...extras, quotedCents: quote(who) };
}

// Called after sign-in: what the card is charged, in cents.
export function total(who: Visitor, order: Order): number {
  const price = order.quotedCents ?? quote(who);

  const coupon = COUPONS[order.coupon ?? "none"];
  const credit = CREDITS[order.credit ?? "none"];

  return Math.max(COST, price - coupon - credit);
}
