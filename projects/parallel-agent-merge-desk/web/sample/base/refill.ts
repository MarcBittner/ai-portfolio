import type { Subscription } from "./types";

// The nightly job: whose medication leaves the pharmacy today.
export function dueToShip(subs: Subscription[], day: number): string[] {
  return subs
    .filter((s) => s.status === "active" && s.nextShipDay <= day)
    .map((s) => s.patient);
}
