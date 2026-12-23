import { DOWNSELL_PRICE, START_PAGE, addOnMargin, mainMargin, type PageSpec } from "./domain.js";

export interface Arm { visitors: number; orders: number; conversion_pct: number; order_value_cents: number; margin_per_visitor_cents: number }
export interface Canary { control: Arm; variant: Arm; promote: boolean; reason: string }

export const TOTAL_VISITORS = 20000;

/** A fixed formula standing in for shoppers. It reacts to price only, never to wording. */
export function traffic(page: PageSpec, visitors: number): Arm {
  const rate = 0.032 * (START_PAGE.price_cents / page.price_cents) ** 1.4;
  const take = Math.min(0.5, 0.22 * (START_PAGE.upsell_price_cents / page.upsell_price_cents) ** 1.2);
  const downTake = (1 - take) * 0.08;
  const orders = Math.round(visitors * rate);
  const value = page.price_cents + take * page.upsell_price_cents + downTake * DOWNSELL_PRICE;
  const margin = mainMargin(page.price_cents) + take * addOnMargin(page.upsell_price_cents) + downTake * addOnMargin(DOWNSELL_PRICE, 300);
  return {
    visitors, orders,
    conversion_pct: +((orders / visitors) * 100).toFixed(2),
    order_value_cents: Math.round(value),
    margin_per_visitor_cents: +((orders * margin) / visitors).toFixed(2),
  };
}

const delta = (a: number, b: number) => `${a >= b ? "+" : ""}${(((a - b) / b) * 100).toFixed(1)}%`;

export function canary(live: PageSpec, next: PageSpec, sharePct: number): Canary {
  const n = Math.round((TOTAL_VISITORS * sharePct) / 100);
  const control = traffic(live, TOTAL_VISITORS - n);
  const variant = traffic(next, n);
  const promote = variant.margin_per_visitor_cents >= control.margin_per_visitor_cents;
  const reason = `Conversion ${delta(variant.conversion_pct, control.conversion_pct)}, margin per visitor ${delta(variant.margin_per_visitor_cents, control.margin_per_visitor_cents)}. ` +
    (promote ? "Margin held, so the new version takes all traffic." : "Margin fell, so the old version stays live.");
  return { control, variant, promote, reason };
}
