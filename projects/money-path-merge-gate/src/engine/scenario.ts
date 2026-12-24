import type { Resting } from "./book.js";
import type { SignedOrder } from "./intake.js";
import type { Position, Prices } from "./perp.js";
import { CHAIN_ID } from "./intake.js";

export interface Scenario {
  book: Resting[];
  takers: { side: "buy" | "sell"; size: number }[];
  positions: Position[];
  ticks: Prices[];
  orders: { order: SignedOrder; at: number; notional: number }[];
}

export function replayScenario(seed = 7): Scenario {
  let s = seed;
  const rand = () => (s = (s * 48271) % 2147483647) / 2147483647;
  const mid = 62000;

  const book: Resting[] = [];
  let seq = 0;
  for (let level = 1; level <= 12; level++) {
    for (let i = 0; i < 4; i++) {
      for (const side of ["sell", "buy"] as const) {
        const price = mid + (side === "sell" ? level : -level) * 10;
        book.push({ id: `m${seq}`, side, price, size: Math.round((0.05 + rand()) * 100) / 100, seq: seq++ });
      }
    }
  }
  const takers = Array.from({ length: 60 }, (_, i) => ({
    side: i % 2 ? ("sell" as const) : ("buy" as const),
    size: Math.round((0.1 + rand() * 1.4) * 1000) / 1000,
  }));

  const positions: Position[] = Array.from({ length: 200 }, (_, i) => {
    const long = rand() < 0.65;
    const leverage = 3 + Math.floor(rand() * 18);
    const size = Math.round((0.02 + rand() * 0.6) * 1000) / 1000;
    const entry = mid * (1 + (rand() - 0.5) * 0.02);
    return { trader: `t${i}`, long, size, entry, margin: (entry * size) / leverage };
  });

  // Ticks 30-32: one thin-book print far from the oracle.
  const ticks: Prices[] = Array.from({ length: 60 }, (_, i) => {
    const oracle = mid * (1 + 0.004 * Math.sin(i / 7) - 0.0002 * i);
    const wick = i >= 30 && i <= 32;
    const last = wick ? oracle * 0.925 : oracle * (1 + (rand() - 0.5) * 0.001);
    const bid = oracle * (wick ? 0.996 : 0.9999);
    return { oracle, bid, ask: oracle * 1.0001, last };
  });

  const orders: Scenario["orders"] = [];
  for (let i = 0; i < 80; i++) {
    const order = { account: `t${i % 25}`, nonce: i, chainId: CHAIN_ID, expiresAt: 1000 + i };
    const notional = Math.round(200 + rand() * 4000);
    orders.push({ order, at: 900 + i, notional });
    if (i % 16 === 5) orders.push({ order, at: 900 + i, notional });
  }
  return { book, takers, positions, ticks, orders };
}
