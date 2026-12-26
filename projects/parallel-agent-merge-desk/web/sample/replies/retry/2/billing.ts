import type { Subscription } from "./types";

export interface Card { charge(cents: number, key?: string): "paid" | "declined" | "timeout" }

export function renew(sub: Subscription, cents: number, card: Card): Subscription {
  const key = `renewal-${sub.patient}-${sub.nextShipDay}`;
  let answer = card.charge(cents, key);
  if (answer === "timeout") answer = card.charge(cents, key);
  return { ...sub, status: answer === "paid" ? "active" : "past_due" };
}
