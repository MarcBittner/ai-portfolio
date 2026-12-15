import { mulberry32 } from './prng';
import type { AssetId, Candle } from './types';

export const CANDLE_COUNT = 720;

type Shock = { at: number; len: number; pct: number };
const SEED: Record<AssetId, number> = { NMB: 1101, QTZ: 2202 };
const START: Record<AssetId, number> = { NMB: 42.5, QTZ: 180 };
const SHOCKS: Record<AssetId, Shock[]> = {
  NMB: [
    { at: 30, len: 4, pct: -0.03 },
    { at: 60, len: 6, pct: 0.025 },
    { at: 300, len: 5, pct: -0.035 },
  ],
  QTZ: [
    { at: 45, len: 4, pct: -0.04 },
    { at: 120, len: 6, pct: 0.03 },
  ],
};

const round4 = (x: number) => Math.round(x * 1e4) / 1e4;

export function genCandles(asset: AssetId, n = CANDLE_COUNT): Candle[] {
  const rnd = mulberry32(SEED[asset]);
  const out: Candle[] = [];
  let prev = START[asset];
  for (let i = 0; i < n; i++) {
    const u = rnd();
    const wick = rnd() * 0.003;
    let r = 0;
    if (i > 0) {
      const shock = SHOCKS[asset].find((s) => i >= s.at && i < s.at + s.len);
      r = shock ? shock.pct : (u * 2 - 1) * 0.012;
    }
    const o = prev;
    const c = round4(o * (1 + r));
    out.push({ i, o, h: round4(Math.max(o, c) * (1 + wick)), l: round4(Math.min(o, c) * (1 - wick)), c });
    prev = c;
  }
  return out;
}

export function allCandles(): Record<AssetId, Candle[]> {
  return { NMB: genCandles('NMB'), QTZ: genCandles('QTZ') };
}
