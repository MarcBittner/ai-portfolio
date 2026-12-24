import type { Below, Missed } from "./check";
import { price, type Priced } from "./price";
import type { Cart, Code, Settings } from "./types";

export interface Group { key: string; label: string; count: number; cart: Cart; today: Priced; launch: Priced; fault: "below" | "missed"; why: string }

function label(cart: Cart): string {
  const items = cart.lines.map((l) => `${l.quantity} × ${l.merchandise.title}${l.sellingPlanAllocation ? " (subscription)" : ""}`).join(" + ");
  return cart.code ? `${items}, code ${cart.code}` : items;
}
export const dollars = (cents: number) => (cents < 0 ? "-" : "") + (Math.abs(cents) / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

/** Carts that go wrong in the same way for the same goods, as one row. */
export function groups(below: Below[], missed: Missed[], codes: Code[], s: Settings): Group[] {
  const out = new Map<string, Group>();
  const add = (cart: Cart, fault: Group["fault"], launch: Priced, today: () => Priced, why: string) => {
    const key = `${fault}|${label(cart)}|${launch.paid}|${why}`;
    const known = out.get(key);
    if (known) known.count++;
    else out.set(key, { key, label: label(cart), count: 1, cart, launch, today: today(), fault, why });
  };
  for (const b of below) add(b.cart, "below", b.launch, () => b.today, `Sells ${dollars(Math.round(s.floor * 100) - b.launch.contribution)} below your floor`);
  for (const m of missed) {
    const why = m.error ? `The function failed. ${m.error}` : m.got > 0 ? `Promised ${dollars(m.promised)} off, gets ${dollars(m.got)}` : `Promised ${dollars(m.promised)} off, gets nothing`;
    add(m.cart, "missed", m.launch, () => price(m.cart, null, codes, s), why);
  }
  return [...out.values()].sort((a, b) => b.count - a.count);
}
