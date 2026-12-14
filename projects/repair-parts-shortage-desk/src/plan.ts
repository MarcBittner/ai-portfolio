import type { Offer, Part } from "./catalog";
import type { OrderLine, Match } from "./match";

export interface Alternate { partId: string; mpn: string; stock: number; price: number; allowed: boolean; reasons: string[] }
export interface Buy { supplier: string; sku: string; qty: number; price: number }
export interface PartPlan {
  partId: string; mpn: string; refs: string[]; need: number; stock: number; short: number;
  substituteId: string | null; substituteMpn: string | null; buys: Buy[]; flags: string[]; alternates: Alternate[];
}
export interface Plan { vehicles: number; ready: number; cost: number; shortParts: number; unmatchedLines: number; parts: PartPlan[] }

const total = (offers: Offer[]) => offers.reduce((n, o) => n + o.stock, 0);

/** Reasons `alt` cannot replace `original` on the same vehicle without a different job. */
export function substitutionProblems(original: Part, alt: Part): string[] {
  const out: string[] = [];
  if (alt.category !== original.category) return [`is a ${alt.category}`];
  if (alt.fit !== original.fit) out.push(`fits ${alt.fit}, not the ${original.fit}`);
  if (original.value !== null && alt.value !== original.value) out.push("different size");
  if (original.rating !== null && (alt.rating ?? 0) < original.rating) {
    out.push(`rated ${alt.rating} CCA, below the ${original.rating} CCA the vehicle needs`);
  }
  if (original.grade !== null && (alt.grade ?? 99) > original.grade) out.push(`grade ${alt.grade} is below the grade on the order`);
  if (original.family !== alt.family) out.push("compatibility family differs");
  if (alt.lifecycle === "discontinued") out.push("discontinued");
  return out;
}

export function buildPlan(
  lines: OrderLine[], matches: Match[], vehicles: number, needByDays: number,
  parts: Part[], offers: Offer[], substitutes: Map<string, string>,
): Plan {
  const byId = new Map(parts.map((p) => [p.id, p]));
  const offersFor = (id: string) => offers.filter((o) => o.partId === id).sort((a, b) => a.price - b.price);

  const demand = new Map<string, { perVehicle: number; refs: string[] }>();
  lines.forEach((line, i) => {
    const id = matches[i].partId;
    if (!id) return;
    const d = demand.get(id) ?? { perVehicle: 0, refs: [] };
    d.perVehicle += line.qty;
    d.refs.push(line.ref);
    demand.set(id, d);
  });

  // Stock is drawn down once, so two order lines (or a substitute also used directly) cannot both claim it.
  const left = new Map(offers.map((o) => [o.sku, o.stock]));
  const take = (id: string, want: number, buys: Buy[]) => {
    for (const o of offersFor(id)) {
      const qty = Math.min(want, left.get(o.sku)!);
      if (qty > 0) {
        buys.push({ supplier: o.supplier, sku: o.sku, qty, price: o.price });
        left.set(o.sku, left.get(o.sku)! - qty);
        want -= qty;
      }
    }
    return want;
  };

  const rows = [...demand].map(([id, d]) => {
    const need = d.perVehicle * vehicles;
    const buys: Buy[] = [];
    return { id, d, need, buys, short: take(id, need, buys) };
  });

  let ready = vehicles;
  const out: PartPlan[] = rows.map((r) => {
    const part = byId.get(r.id)!;
    const own = offersFor(r.id);
    const sub = substitutes.get(r.id);
    const subPart = sub ? byId.get(sub) : undefined;
    const short = subPart && r.short ? take(subPart.id, r.short, r.buys) : r.short;
    ready = Math.min(ready, Math.floor((r.need - short) / r.d.perVehicle));

    const flags: string[] = [];
    if (short) {
      const soonest = Math.min(...own.map((o) => o.restockDays));
      flags.push(soonest <= needByDays
        ? `short ${short}; restock in ${soonest} days is before the need date`
        : `short ${short}; earliest restock ${soonest} days, need in ${needByDays}`);
    }
    if (part.lifecycle !== "active") flags.push(part.lifecycle === "superseded" ? "superseded: order the replacement number" : "discontinued");
    if (own.length === 1) flags.push("single supplier");

    const alternates = r.short
      ? parts
        .filter((p) => p.id !== r.id && p.category === part.category && (p.value === part.value))
        .map((p) => {
          const reasons = substitutionProblems(part, p);
          const o = offersFor(p.id);
          return { partId: p.id, mpn: p.mpn, stock: total(o), price: o[0]?.price ?? 0, allowed: !reasons.length, reasons };
        })
        .sort((a, b) => Number(b.allowed) - Number(a.allowed) || a.price - b.price)
      : [];

    return {
      partId: r.id, mpn: part.mpn, refs: r.d.refs, need: r.need, stock: total(own), short,
      substituteId: subPart?.id ?? null, substituteMpn: subPart?.mpn ?? null, buys: r.buys, flags, alternates,
    };
  });

  const unmatched = matches.filter((m) => !m.partId).length;
  return {
    vehicles,
    ready,
    cost: Math.round(out.flatMap((p) => p.buys).reduce((s, b) => s + b.qty * b.price, 0) * 100) / 100,
    shortParts: out.filter((p) => p.short).length,
    unmatchedLines: unmatched,
    parts: out.sort((a, b) => b.short - a.short),
  };
}
