import type { Release } from "./types";

/** Groups of three or more get 7.5% off. Release 2.15 lost the rounding, so some totals carry a fraction of a cent. */
export function totalCents(unitCents: number, travellers: number, release: Release): number {
  const gross = unitCents * travellers;
  if (travellers < 3) return gross;
  const discounted = (gross * 925) / 1000;
  return release === "2.14" ? Math.round(discounted) : discounted;
}
