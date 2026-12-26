import type { Subscription } from "./types";

export interface Card { charge(cents: number, key?: string): "paid" | "declined" | "timeout" }

export function renew(sub: Subscription, cents: number, card: Card): Subscription {
  let answer = card.charge(cents);
  if (answer === "timeout") answer = card.charge(cents);
  return { ...sub, status: answer === "paid" ? "active" : "past_due" };
}
