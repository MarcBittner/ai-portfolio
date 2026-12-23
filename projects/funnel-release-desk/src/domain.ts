import { z } from "zod";

export const PageSpec = z.object({
  headline: z.string().trim().min(8).max(80),
  subhead: z.string().trim().min(8).max(140),
  bullets: z.array(z.string().trim().min(3).max(90)).length(3),
  cta: z.string().trim().min(2).max(30),
  price_cents: z.number().int().min(500).max(20000),
  upsell_title: z.string().trim().min(3).max(60),
  upsell_price_cents: z.number().int().min(500).max(20000),
  terms: z.string().trim().max(200),
}).strict();
export type PageSpec = z.infer<typeof PageSpec>;

export const Guardrails = z.object({
  min_margin_pct: z.number().int().min(0).max(90),
  max_price_change_pct: z.number().int().min(1).max(100),
  canary_pct: z.number().int().min(5).max(50),
  agent_may_publish: z.boolean(),
}).strict();
export type Guardrails = z.infer<typeof Guardrails>;

export const Goal = z.enum(["conversion", "order_value", "copy"]);
export type Goal = z.infer<typeof Goal>;

export const PRODUCT = "Dusk magnesium gummies";
export const COSTS = { unit: 900, shipping: 650, fee_pct: 2.9, fee_fixed: 30 };
export const DOWNSELL_PRICE = 1200;

export const START_PAGE: PageSpec = {
  headline: "Wind down with magnesium at night",
  subhead: "Two gummies after dinner, part of a calmer evening routine.",
  bullets: ["200 mg magnesium glycinate per serving", "No added sugar", "30-day money-back guarantee"],
  cta: "Get my jar",
  price_cents: 3400,
  upsell_title: "a second jar at 30% off",
  upsell_price_cents: 2380,
  terms: "One-time purchase. No subscription. 30-day refunds.",
};

export const START_GUARDRAILS: Guardrails = { min_margin_pct: 45, max_price_change_pct: 20, canary_pct: 20, agent_may_publish: false };

export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;

const fee = (cents: number) => Math.round((cents * COSTS.fee_pct) / 100);
/** Contribution margin of the first jar, after product, shipping and card fees. */
export const mainMargin = (price: number) => price - COSTS.unit - COSTS.shipping - fee(price) - COSTS.fee_fixed;
/** An add-on ships in the same box and shares the fixed card fee. */
export const addOnMargin = (price: number, unit = COSTS.unit) => price - unit - fee(price);
export const marginPct = (price: number) => (mainMargin(price) / price) * 100;

export function lowestPrice(g: Guardrails, livePrice: number): number {
  let p = Math.ceil((livePrice * (100 - g.max_price_change_pct)) / 10000) * 100;
  while (p < 20000 && marginPct(p) < g.min_margin_pct) p += 100;
  return p;
}
