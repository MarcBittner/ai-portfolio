import { round } from "./book.js";

export const MAINTENANCE = 0.025;
export const TAKER_FEE_RATE = 0.00045;

export interface Position { trader: string; long: boolean; size: number; entry: number; margin: number }
export interface Prices { oracle: number; bid: number; ask: number; last: number }

export function markPrice(p: Prices): number {
  return [p.oracle, (p.bid + p.ask) / 2, p.last].sort((a, b) => a - b)[1]!;
}

export function equity(pos: Position, price: number): number {
  return pos.margin + (pos.long ? 1 : -1) * (price - pos.entry) * pos.size;
}

export function isLiquidatable(pos: Position, price: number): boolean {
  return equity(pos, price) < pos.size * price * MAINTENANCE;
}

export function liquidationPrice(long: boolean, entry: number, size: number, margin: number): number {
  const d = long ? 1 : -1;
  return Math.max(0, (d * entry - margin / size) / (d - MAINTENANCE));
}

export function fundingRate(mark: number, oracle: number, cap: number): number {
  const raw = (mark - oracle) / oracle / 8;
  return Math.max(-cap, Math.min(cap, raw));
}

export const feePerFill = (price: number, size: number) => price * size * TAKER_FEE_RATE;
export const feeRoundedUp = (price: number, size: number) => Math.ceil(price * size * TAKER_FEE_RATE * 100) / 100;
export const money = (x: number) => round(x, 2);
