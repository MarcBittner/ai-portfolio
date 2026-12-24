import { ownOrders } from "./rules";
import type { Case } from "./types";

/** Where paging, privacy and money go wrong in practice. A pass only means something if these were tried. */
export const SITUATIONS: { id: string; text: string; holds: (c: Case) => boolean }[] = [
  {
    id: "tie", text: "Two orders placed in the same second, split by a page break",
    holds: (c) => breaks(c).some(([above, below]) => above.placedAt === below.placedAt),
  },
  {
    id: "foreign-tie", text: "Another company's order in the same second as the last one on a page",
    holds: (c) => breaks(c).some(([above]) => c.orders.some((o) => o.company !== c.viewer && o.placedAt === above.placedAt)),
  },
  { id: "late", text: "A new order arriving after the buyer opened page 1", holds: (c) => c.late !== null && breaks(c).length > 0 },
  {
    id: "full", text: "A last page that is exactly full",
    holds: (c) => ownOrders(c).length > 0 && ownOrders(c).length % c.pageSize === 0,
  },
  { id: "no-invoice", text: "An order that has no invoice yet", holds: (c) => ownOrders(c).some((o) => o.invoice === null) },
  {
    id: "part-cent", text: "A discount that leaves part of a cent on a line",
    holds: (c) => ownOrders(c).some((o) => o.lines.some((l) => (l.quantity * l.unitCents * o.discountBp) % 10_000 !== 0)),
  },
  { id: "long-page", text: "A page of 20 orders or more", holds: (c) => Math.min(c.pageSize, ownOrders(c).length) >= 20 },
];

function breaks(c: Case) {
  const own = ownOrders(c);
  return own.flatMap((o, i) => (i + 1 < own.length && (i + 1) % c.pageSize === 0 ? [[o, own[i + 1]!] as const] : []));
}

export const tally = (cases: Case[]): Record<string, number> =>
  Object.fromEntries(SITUATIONS.map((s) => [s.id, cases.filter(s.holds).length]));

/** A test may ask several times about one list of orders. Each list counts once. */
export const tallyTests = (tried: Case[]): Record<string, number> =>
  Object.fromEntries(SITUATIONS.map((s) => [s.id, new Set(tried.filter(s.holds).map((c) => JSON.stringify([c.viewer, c.orders, c.late]))).size]));
