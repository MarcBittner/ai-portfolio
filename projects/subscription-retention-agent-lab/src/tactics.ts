import type { Subscriber } from "./data.ts";

export type TacticId = "skip_next" | "slower_cadence" | "free_shipping" | "discount_10" | "swap_product";
export type Tactic = { id: TacticId; name: string; costUsd: (s: Subscriber) => number; offer: string };

export const TACTICS: Tactic[] = [
  { id: "skip_next", name: "Offer a free skip", costUsd: () => 0, offer: "skip your next order with one click, no charge" },
  { id: "slower_cadence", name: "Ship less often", costUsd: (s) => s.priceUsd * 0.15, offer: "move to a slower delivery schedule" },
  { id: "free_shipping", name: "Free shipping on next order", costUsd: () => 6, offer: "free shipping on your next order" },
  { id: "discount_10", name: "10% off next order", costUsd: (s) => s.priceUsd * 0.1, offer: "10% off your next order" },
  { id: "swap_product", name: "Suggest a product swap", costUsd: () => 2, offer: "swap to a product that suits you better" },
];

/** Hidden ground truth the agent never sees: how much each tactic cuts the 90-day churn chance, by cause. */
export function trueEffect(t: TacticId, s: Subscriber): number {
  const has = (r: string) => s.reasons.some((x) => x.includes(r));
  const table: Record<TacticId, number> = {
    skip_next: has("skipped") || has("too often") ? 0.35 : 0.05,
    slower_cadence: has("too often") ? 0.4 : 0.03,
    free_shipping: has("late delivery") ? 0.3 : 0.06,
    discount_10: s.usedDiscountCode ? -0.05 : has("opened no email") ? 0.02 : 0.1,
    swap_product: has("opened no email") ? 0.15 : 0.08,
  };
  return table[t];
}

/** The agent's first guess from the reasons on file; the experiment decides whether the guess ships. */
export function propose(s: Subscriber): TacticId {
  if (s.reasons.some((r) => r.includes("too often"))) return "slower_cadence";
  if (s.reasons.some((r) => r.includes("skipped"))) return "skip_next";
  if (s.reasons.some((r) => r.includes("late delivery"))) return "free_shipping";
  if (s.reasons.some((r) => r.includes("opened no email"))) return "swap_product";
  return "discount_10";
}
