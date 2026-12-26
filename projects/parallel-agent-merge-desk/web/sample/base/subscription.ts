import type { Subscription } from "./types";

export function cancel(sub: Subscription): Subscription {
  return { ...sub, status: "cancelled" };
}
