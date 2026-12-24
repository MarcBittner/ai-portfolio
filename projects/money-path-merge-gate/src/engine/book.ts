export type Side = "buy" | "sell";
export interface Resting { id: string; side: Side; price: number; size: number; seq: number }
export interface Fill { makerId: string; price: number; size: number }
export type Priority = (a: Resting, b: Resting) => number;

export const priceTime: Priority = (a, b) =>
  a.price !== b.price ? (a.side === "sell" ? a.price - b.price : b.price - a.price) : a.seq - b.seq;

export const priceSize: Priority = (a, b) =>
  a.price !== b.price ? (a.side === "sell" ? a.price - b.price : b.price - a.price) : b.size - a.size;

export function match(
  book: Resting[], side: Side, size: number, limit: number | null, priority: Priority = priceTime,
): { fills: Fill[]; unfilled: number; book: Resting[] } {
  const rest = book.map((o) => ({ ...o }));
  const makers = rest
    .filter((o) => o.side !== side && (limit === null || (side === "buy" ? o.price <= limit : o.price >= limit)))
    .sort(priority);
  const fills: Fill[] = [];
  let left = size;
  for (const m of makers) {
    if (left <= 1e-9) break;
    const take = Math.min(left, m.size);
    fills.push({ makerId: m.id, price: m.price, size: round(take, 6) });
    m.size = round(m.size - take, 6);
    left = round(left - take, 6);
  }
  return { fills, unfilled: left, book: rest.filter((o) => o.size > 1e-9) };
}

export function averagePrice(fills: Fill[]): number {
  const size = fills.reduce((s, f) => s + f.size, 0);
  return size ? fills.reduce((s, f) => s + f.price * f.size, 0) / size : 0;
}

export function round(x: number, places = 2): number {
  const k = 10 ** places;
  return Math.round((x + Number.EPSILON) * k) / k;
}
