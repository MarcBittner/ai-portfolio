import { z } from "zod";
import { money } from "./domain.js";

export const Platform = z.enum(["shopify", "woocommerce", "bigcommerce", "custom", "none"]);
export type Platform = z.infer<typeof Platform>;

export const OrderRequest = z.object({
  platform: Platform,
  add_upsell: z.boolean(),
  idempotency_key: z.string().min(8).max(64),
}).strict();

export interface Line { sku: string; price_cents: number }

export function platformPayload(platform: Platform, lines: Line[], ref: string): object {
  const total = lines.reduce((s, l) => s + l.price_cents, 0);
  const amount = (c: number) => money(c).slice(1);
  switch (platform) {
    case "shopify":
      return { order: { line_items: lines.map((l) => ({ sku: l.sku, quantity: 1, price: amount(l.price_cents) })), financial_status: "paid", source_identifier: ref } };
    case "woocommerce":
      return { set_paid: true, line_items: lines.map((l) => ({ sku: l.sku, quantity: 1, total: amount(l.price_cents) })), meta_data: [{ key: "funnel_ref", value: ref }] };
    case "bigcommerce":
      return { products: lines.map((l) => ({ sku: l.sku, quantity: 1, price_inc_tax: +amount(l.price_cents) })), external_order_id: ref };
    case "custom":
      return { event: "order.paid", ref, total_cents: total, lines };
    case "none":
      return { stored_in: "funnel order service", ref, total_cents: total, lines };
  }
}
