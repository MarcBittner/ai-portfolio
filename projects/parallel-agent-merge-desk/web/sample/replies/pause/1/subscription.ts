import type { Subscription } from "./types";

export function cancel(sub: Subscription): Subscription {
  return { ...sub, status: "cancelled" };
}

export function pause(sub: Subscription): Subscription {
  return { ...sub, status: "paused", nextShipDay: Infinity };
}

export function resume(sub: Subscription, day: number): Subscription {
  return { ...sub, status: "active", nextShipDay: Math.max(sub.nextShipDay, day + 2) };
}
