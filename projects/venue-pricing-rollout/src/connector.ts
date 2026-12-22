import type { Customer, Settings, Slot } from "./types.js";

export function readSlots(customer: Customer, s: Settings, rows: Record<string, string>[]): { slots: Slot[]; duplicates: number } {
  const seen = new Set<string>();
  const slots: Slot[] = [];
  for (const r of rows) {
    const id = r.class_id ?? r.Ref;
    if (seen.has(id)) continue;
    seen.add(id);
    const starts = r.starts_at ?? r.Start;
    const price = Number(r[s.priceColumn]) / (s.priceUnit === "cents" ? 100 : 1);
    const promo = starts === `${customer.promo.day}T${customer.promo.time}`;
    if ("class_id" in r) {
      const cancelled = Number(r.cancelled);
      const sold = Number(r.booked) - (s.cancelled === "free" ? cancelled : 0);
      slots.push({ id, starts, capacity: Number(r.spots), sold, price, held: r.kind === "private_hold", cancelled, promo });
    } else {
      const cancelled = r.State === "Cancelled" ? 1 : 0;
      const sold = r.State === "Confirmed" || (cancelled && s.cancelled === "sold") ? 1 : 0;
      slots.push({ id, starts, capacity: 1, sold, price, held: r.State === "Hold", cancelled, promo });
    }
  }
  return { slots, duplicates: rows.length - seen.size };
}

export function writePrice(row: Record<string, string>, customer: Customer, price: number): void {
  const column = customer.publicPriceColumn;
  row[column] = customer.priceUnit === "cents" ? String(Math.round(price * 100)) : price.toFixed(2);
}
