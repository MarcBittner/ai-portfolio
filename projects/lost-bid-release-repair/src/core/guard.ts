// The guard many teams use: compare the new version with the old one every 5 minutes.
import { START, SWITCH_TAKES, type Answer, type Ms } from './types.js';

const EVERY = 5 * 60_000;
const NEEDED = 3;
/** Two-sided 1 percent. */
const Z = 2.576;
const FEWEST = 30;

const p95 = (xs: number[]) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length * 0.95)] ?? 0;
const share = (xs: Answer[], f: (a: Answer) => boolean) => (xs.length ? xs.filter(f).length / xs.length : 0);

export function refusalZ(refusedNew: number, nNew: number, refusedOld: number, nOld: number): number {
  const p = (refusedNew + refusedOld) / (nNew + nOld);
  const se = Math.sqrt(p * (1 - p) * (1 / nNew + 1 / nOld));
  return se === 0 ? 0 : (refusedNew / nNew - refusedOld / nOld) / se;
}

/** The time the share would have gone back to zero, or null. */
export function usualGuard(answers: readonly Answer[]): Ms | null {
  const sorted = [...answers].sort((a, b) => a.answeredAt - b.answeredAt);
  const last = sorted[sorted.length - 1]?.answeredAt ?? START;
  const total = { 1: { n: 0, refused: 0 }, 2: { n: 0, refused: 0 } };
  let i = 0;
  let bad = 0;
  for (let at = START + EVERY; at < last + EVERY; at += EVERY) {
    const window: Record<1 | 2, Answer[]> = { 1: [], 2: [] };
    while (i < sorted.length && sorted[i]!.answeredAt <= at) {
      const a = sorted[i++]!;
      window[a.version].push(a);
      total[a.version].n++;
      if (!a.accepted) total[a.version].refused++;
    }
    const [old, fresh] = [window[1], window[2]];
    if (fresh.length < 10 || !old.length) continue;
    const errors = share(fresh, (a) => a.error) > share(old, (a) => a.error) + 0.01;
    const slow = p95(fresh.map((a) => a.latency)) > 1.5 * p95(old.map((a) => a.latency)) + 200;
    // The test on refusals counts over the whole release, and one odd look must not be enough.
    const differs = total[2].n >= FEWEST && Math.abs(refusalZ(total[2].refused, total[2].n, total[1].refused, total[1].n)) > Z;
    bad = errors || slow || differs ? bad + 1 : 0;
    if (bad >= NEEDED) return at + SWITCH_TAKES;
  }
  return null;
}
