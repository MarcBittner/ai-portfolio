/**
 * The 12 made-up firms. `fullFirm` is a firm as it "really" is, used only to measure how often the check is wrong.
 * `standIn` is what the check runs on: a firm made up again from five counts of the real one.
 * Both were fixed before the first count.
 */
import type { FirmPlan } from './data.js';
import { random } from './random.js';

export const SEED = 20270101;

export interface Counts { name: string; total: number; matters: number; waiting: number; largest: number; median: number; discounted: number }

// total entries, matters waiting, waiting entries per matter, and a group of big matters opened together
const SHAPES: [number, number, number, [number, number]?][] = [
  [4_000, 12, 30], [9_000, 25, 32], [16_000, 42, 34], [28_000, 70, 36], [50_000, 125, 36], [85_000, 205, 37],
  [140_000, 330, 38], [230_000, 520, 38, [4, 1_500]], [380_000, 800, 40], [620_000, 1_150, 40, [5, 2_500]],
  [1_100_000, 2_200, 40, [4, 5_000]], [2_000_000, 4_600, 40, [5, 6_000]],
];
export const NAMES = SHAPES.map((_, i) => `Firm ${'ABCDEFGHIJKL'[i]}`);

function discounts(matters: number, discounted: number, next: () => number) {
  const out = Array.from({ length: matters }, (_, i) => (i < discounted ? [5, 10, 15][Math.floor(next() * 3)] : 0));
  return shuffle(out, next);
}
function shuffle<T>(all: T[], next: () => number): T[] {
  for (let i = all.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [all[i], all[j]] = [all[j], all[i]];
  }
  return all;
}
/** Nudges the sizes, never below 1 or above `cap`, until they add up to `sum`. */
function settle(sizes: number[], sum: number, cap: number, next: () => number) {
  let rest = sum - sizes.reduce((a, b) => a + b, 0);
  while (rest !== 0) {
    const i = Math.floor(next() * sizes.length);
    const step = Math.sign(rest);
    if (sizes[i] + step >= 1 && sizes[i] + step <= cap) { sizes[i] += step; rest -= step; }
  }
  return sizes;
}

export function fullFirm(i: number): FirmPlan {
  const [total, matters, mean, group] = SHAPES[i];
  const next = random(SEED + i);
  const [count, size] = group ?? [0, 0];
  const waiting = matters * mean;
  const raw = Array.from({ length: matters - count }, () => Math.exp(0.9 * Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next())));
  const scale = (waiting - count * size) / raw.reduce((a, b) => a + b, 0);
  const sizes = settle(raw.map((x) => Math.max(1, Math.round(x * scale))), waiting - count * size, total, next);
  if (group) sizes.splice(Math.floor(next() * sizes.length), 0, ...Array<number>(count).fill(size));
  return { name: NAMES[i], total, sizes, discounts: discounts(matters, Math.round(matters * (0.3 + 0.2 * next())), next), seed: SEED + 100 + i };
}

export function countsOf(plan: FirmPlan): Counts {
  const sorted = [...plan.sizes].sort((a, b) => a - b);
  return {
    name: plan.name, total: plan.total, matters: sorted.length, waiting: sorted.reduce((a, b) => a + b, 0),
    largest: sorted[sorted.length - 1], median: sorted[Math.floor(sorted.length / 2)], discounted: plan.discounts.filter(Boolean).length,
  };
}

/** Half the matters at or below the middle one, one as large as the largest, the rest bent to add up. */
export function standIn(c: Counts, i: number): FirmPlan {
  const next = random(SEED + 200 + i);
  const below = Math.floor(c.matters / 2);
  const low = Array.from({ length: below }, () => 1 + Math.floor(next() * c.median));
  const above = c.matters - below - 2;
  const rest = c.waiting - low.reduce((a, b) => a + b, 0) - c.median - c.largest;
  const draws = Array.from({ length: above }, next);
  const make = (p: number) => draws.map((u) => Math.round(c.median + (c.largest - c.median) * u ** p));
  let lo = 0.01, hi = 200;
  for (let step = 0; step < 60; step++) {
    const p = (lo + hi) / 2;
    if (make(p).reduce((a, b) => a + b, 0) > rest) lo = p; else hi = p;
  }
  const high = settle(make(hi), rest, c.largest, next);
  const sizes = shuffle([...low, c.median, ...high, c.largest], next);
  return { name: c.name, total: c.total, sizes, discounts: discounts(c.matters, c.discounted, next), seed: SEED + 300 + i };
}
