import type { Subscription } from "./types";

// The nightly job: whose medication leaves the pharmacy today.
export function dueToShip(subs: Subscription[], day: number): string[] {
  const packDay = day + 3;
  return subs
    .filter((s) => s.status !== "cancelled" && s.nextShipDay <= packDay)
    .map((s) => s.patient);
}
