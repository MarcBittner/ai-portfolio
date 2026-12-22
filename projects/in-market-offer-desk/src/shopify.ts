import { createHmac, timingSafeEqual } from "node:crypto";

export const sign = (body: Buffer | string, secret: string) => createHmac("sha256", secret).update(body).digest("base64");

export function verify(body: Buffer, header: string | undefined, secret: string): boolean {
  const expected = Buffer.from(sign(body, secret));
  const given = Buffer.from(header ?? "");
  return expected.length === given.length && timingSafeEqual(expected, given);
}

export interface Order {
  id: number;
  shopperId: number;
  totalUsd: number;
  discountUsd: number;
  campaignId: number | null;
}

/** The subset of Shopify's orders/create payload this demo reads; the campaign travels as a discount code. */
export function parseOrder(payload: unknown): Order {
  const p = (payload ?? {}) as {
    id?: unknown;
    customer?: { id?: unknown };
    total_price?: unknown;
    total_discounts?: unknown;
    discount_codes?: { code?: unknown }[];
  };
  const id = Number(p.id);
  const shopperId = Number(p.customer?.id);
  const totalUsd = Number(p.total_price);
  if (!Number.isSafeInteger(id) || !Number.isSafeInteger(shopperId) || !Number.isFinite(totalUsd)) {
    throw new Error("order needs id, customer.id and total_price");
  }
  const code = p.discount_codes?.map((d) => /^OFFER-(\d+)$/.exec(String(d.code))).find(Boolean);
  return { id, shopperId, totalUsd, discountUsd: Number(p.total_discounts) || 0, campaignId: code ? Number(code[1]) : null };
}

export const orderPayload = (o: Order) => ({
  id: o.id,
  customer: { id: o.shopperId },
  total_price: o.totalUsd.toFixed(2),
  total_discounts: o.discountUsd.toFixed(2),
  discount_codes: o.campaignId ? [{ code: `OFFER-${o.campaignId}` }] : [],
});
