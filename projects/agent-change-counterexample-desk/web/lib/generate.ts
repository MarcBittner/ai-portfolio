import type { Case, Order } from "./types";

const START = Date.UTC(2026, 10, 2, 9);
export const at = (ms: number) => new Date(ms).toISOString().slice(0, 19).replace("T", " ");
export const DAY = 86_400_000;
export const dayFrom = (n: number) => at(START + n * DAY);

function random(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

/** Small shops, all allowed by the tables, crowded so that the awkward situations meet each other often. */
export function generate(seed: number, count: number): Case[] {
  const next = random(seed);
  const int = (from: number, to: number) => from + Math.floor(next() * (to - from + 1));
  const pick = <T,>(xs: readonly T[]) => xs[int(0, xs.length - 1)]!;

  return Array.from({ length: count }, (_, n) => {
    const long = n % 20 === 0;
    const size = long ? int(20, 25) : int(1, 8);
    const ids = Array.from({ length: size }, (_, i) => i + 1);
    // Swapped by hand: sort() with a random comparison gives other lists once the browser has optimised it.
    for (let i = size - 1; i > 0; i--) {
      const k = int(0, i);
      [ids[i], ids[k]] = [ids[k]!, ids[i]!];
    }
    const moments = [0, 1000, 1000, DAY, DAY, 3 * DAY];
    const order = (id: number, placedAt: string): Order => ({
      id,
      company: long || next() < 0.6 ? 1 : int(2, 3),
      placedAt,
      discountBp: pick([0, 0, 500, 1000, 1250, 3333]),
      invoice: next() < 0.7 ? `INV-${id}` : null,
      lines: Array.from({ length: int(1, 3) }, () => ({ quantity: int(1, 12), unitCents: int(1, 9999) })),
    });
    return {
      viewer: 1,
      pageSize: long ? 25 : int(1, 4),
      orders: ids.map((id) => order(id, at(START + pick(moments)))),
      late: next() < 0.25 ? order(size + 1, at(START + 9 * DAY)) : null,
    };
  });
}
