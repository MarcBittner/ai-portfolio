import { QUOTE, r6, type AssetId, type Mode } from './types';

export const SCHEDULE: Record<number, Mode> = { 2: 'reject', 4: 'timeout', 6: 'late', 8: 'double' };
export const BACKOFF_MS = [500, 1000, 2000];
export const MAX_ATTEMPTS = 4;

export const modeFor = (seq: number, explicit?: Mode): Mode => explicit ?? SCHEDULE[seq] ?? 'ok';

export function fillDeltas(side: 'buy' | 'sell', asset: AssetId, qty: number, price: number): Record<string, number> {
  const cost = r6(qty * price);
  return side === 'buy' ? { [asset]: qty, [QUOTE]: -cost } : { [asset]: -qty, [QUOTE]: cost };
}
