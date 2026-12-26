import type { Subscription } from "./types";

export interface Card { charge(cents: number, key?: string): "paid" | "declined" | "timeout" }

export function renew(sub: Subscription, cents: number, card: Card): Subscription {
  const answer = card.charge(cents);
  return { ...sub, status: answer === "paid" ? "active" : "past_due" };
}
