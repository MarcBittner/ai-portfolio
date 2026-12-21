import type { Currency } from "./ledger";

export const MID: Record<Exclude<Currency, "USD">, number> = { THB: 35.2, BRL: 5.4, VND: 25400 };
export const SPREAD = 0.006;
export const MINOR: Record<Currency, number> = { USD: 2, THB: 2, BRL: 2, VND: 0 };

export function roundHalfEven(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (Math.abs(d - 0.5) < 1e-9) return f % 2 === 0 ? f : f + 1;
  return Math.round(x);
}

export interface Quote { to: Currency; mid: number; rate: number; usdMinor: number; localMinor: number }

export function quote(to: Exclude<Currency, "USD">, localMinor: number): Quote {
  const mid = MID[to];
  const rate = mid * (1 - SPREAD);
  const localMajor = localMinor / 10 ** MINOR[to];
  const usdMinor = roundHalfEven((localMajor / rate) * 100);
  return { to, mid, rate, usdMinor, localMinor };
}
