import type { Subscription } from "./types";

const IN_TREATMENT = ["active", "past_due"];

// The nightly job: whose medication leaves the pharmacy today.
export function dueToShip(subs: Subscription[], day: number): string[] {
  const packDay = day + 3;
  return subs
    .filter((s) => IN_TREATMENT.includes(s.status) && s.nextShipDay <= packDay)
    .map((s) => s.patient);
}
