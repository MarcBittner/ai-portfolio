import type { Result } from "./check";
import type { Priced } from "./price";
import type { Cart, Code, Settings } from "./types";

export interface Group { key: string; label: string; count: number; cart: Cart; today: Priced; launch: Priced; fault: "loss" | "floor" | "missed" | "extra" | "failed"; why: string }

function label(cart: Cart): string {
  const items = cart.lines.map((l) => `${l.quantity} × ${l.merchandise.title}${l.sellingPlanAllocation ? " (subscription)" : ""}`).join(" + ");
  return cart.code ? `${items}, code ${cart.code}` : items;
}
export const dollars = (cents: number) => (cents < 0 ? "-" : "") + (Math.abs(cents) / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

/** Carts that go wrong in the same way for the same goods, as one row. */
export function groups(r: Pick<Result, "below" | "missed" | "extra" | "failed">, codes: Code[], s: Settings): Group[] {
  const out = new Map<string, Group>();
  const add = ({ cart, today, launch }: { cart: Cart; today: Priced; launch: Priced }, fault: Group["fault"], why: string) => {
    const key = `${fault}|${label(cart)}|${launch.paid}|${why}`;
    const known = out.get(key);
    if (known) known.count++;
    else out.set(key, { key, label: label(cart), count: 1, cart, launch, today, fault, why });
  };
  for (const b of r.below) {
    const left = b.launch.contribution;
    if (left < 0) add(b, "loss", `You lose ${dollars(-left)} on each order`);
    else add(b, "floor", `Leaves ${dollars(left)}, you want ${dollars(Math.round(s.floor * 100))}`);
  }
  const off = (d: { cart: Cart; promised: number; got: number }) => {
    const known = codes.some((c) => c.code === d.cart.code);
    return `Should get ${dollars(d.promised)} off${known ? ` with code ${d.cart.code}` : ""}, gets ${d.got ? dollars(d.got) : "nothing"}`;
  };
  for (const m of r.missed) add(m, "missed", m.error ? `The function failed. ${m.error}` : off(m));
  for (const e of r.extra) add(e, "extra", off(e));
  for (const f of r.failed) add(f, "failed", `The offer is not for this cart, but the function failed on it. ${f.error}`);
  return [...out.values()].sort((a, b) => b.count - a.count);
}
