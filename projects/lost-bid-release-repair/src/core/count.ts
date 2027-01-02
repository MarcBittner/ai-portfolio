// "How often is this right?" Everything here is counted by running the code on made-up cases.
import { cases, hurried, type Needed } from './cases.js';
import { decide, decideSale } from './decide.js';
import { generate } from './generate.js';
import { usualGuard } from './guard.js';
import { dayOf, releases, type Release } from './releases.js';
import { simulate } from './run.js';
import { firstWrongAnswer } from './truth.js';
import type { Ms, Split } from './types.js';

export interface Spread {
  mid: number;
  low: number;
  high: number;
}

export function spread(values: number[]): Spread {
  const s = [...values].sort((a, b) => a - b);
  if (!s.length) return { mid: 0, low: 0, high: 0 };
  const middle = s.length % 2 ? s[(s.length - 1) / 2]! : Math.round((s[s.length / 2 - 1]! + s[s.length / 2]!) / 2);
  return { mid: middle, low: s[0]!, high: s[s.length - 1]! };
}

export interface AfternoonRow {
  seed: number;
  split: Split;
  stoppedAt: Ms | null;
  houses: number;
  reopen: number;
}

export function afternoonRow(seed: number, split: Split): AfternoonRow {
  const day = generate({ seed });
  const run = simulate(day, { split, fault: 'late-time', seed });
  const repairs = decide(day, run);
  return {
    seed,
    split,
    stoppedAt: run.stoppedAt,
    houses: new Set(repairs.findings.filter((f) => f.kind === 'refused').map((f) => f.house)).size,
    reopen: repairs.sales.filter((s) => s.outcome === 'reopen').length,
  };
}

export interface ReleaseCount {
  letThrough: number;
  stoppedForNothing: number;
  /** Faulty releases stopped by chance, before they had answered anything wrongly. */
  stoppedBeforeAnyWrong: number;
  /** Seconds from the first wrong answer to the stop, over the faulty releases stopped after it. */
  seconds: Spread;
  byKind: { kind: string; faulty: boolean; total: number; stopped: number }[];
}

export function countReleases(list: Release[] = releases()): { ours: ReleaseCount; usual: ReleaseCount } {
  const results = list.map((r) => {
    const day = dayOf(r);
    const options = { split: 'bidders' as const, fault: r.fault, seed: r.weather.seed };
    const watched = simulate(day, options);
    const unwatched = simulate(day, { ...options, watch: false });
    return {
      r,
      ours: { stop: watched.stoppedAt, wrong: firstWrongAnswer(day, watched) },
      usual: { stop: usualGuard(unwatched.answers), wrong: firstWrongAnswer(day, unwatched) },
    };
  });
  const count = (who: 'ours' | 'usual'): ReleaseCount => {
    const faulty = results.filter((x) => x.r.fault !== 'none');
    const kinds = [...new Set(results.map((x) => x.r.kind))];
    return {
      letThrough: faulty.filter((x) => x[who].stop === null).length,
      stoppedForNothing: results.filter((x) => x.r.fault === 'none' && x[who].stop !== null).length,
      stoppedBeforeAnyWrong: faulty.filter((x) => x[who].stop !== null && (x[who].wrong === null || x[who].stop < x[who].wrong)).length,
      seconds: spread(
        faulty.flatMap((x) =>
          x[who].stop !== null && x[who].wrong !== null && x[who].stop >= x[who].wrong ? [Math.round((x[who].stop - x[who].wrong) / 1000)] : [],
        ),
      ),
      byKind: kinds.map((kind) => {
        const mine = results.filter((x) => x.r.kind === kind);
        return { kind, faulty: mine[0]!.r.fault !== 'none', total: mine.length, stopped: mine.filter((x) => x[who].stop !== null).length };
      }),
    };
  };
  return { ours: count('ours'), usual: count('usual') };
}

export interface SaleCount {
  shouldOpenLeftClosed: number;
  openedForNothing: number;
  sentToPerson: number;
}

export function countSales(truth: Record<number, Needed>): { total: number; shouldOpen: number; ours: SaleCount; hurried: SaleCount } {
  const { list } = cases();
  const tally = (answer: (c: (typeof list)[number]) => 'open' | 'stand' | 'person'): SaleCount => {
    const given = list.map((c) => ({ said: answer(c), needed: truth[c.id]! }));
    return {
      shouldOpenLeftClosed: given.filter((g) => g.needed === 'open' && g.said === 'stand').length,
      openedForNothing: given.filter((g) => g.needed === 'stand' && g.said === 'open').length,
      sentToPerson: given.filter((g) => g.said === 'person').length,
    };
  };
  return {
    total: list.length,
    shouldOpen: list.filter((c) => truth[c.id] === 'open').length,
    ours: tally((c) => {
      const d = decideSale(c.facts);
      return d === null ? 'stand' : d.outcome === 'reopen' ? 'open' : d.outcome;
    }),
    hurried: tally((c) => (hurried(c.facts) ? 'open' : 'stand')),
  };
}
