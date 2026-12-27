/** Best against best: the highest rate each layout can serve in time, over its own settings. */

import type { Server } from "./hardware";
import { onTime, simulate, span, type Failure, type Layout, type Limits, type Links, type Outcome } from "./simulate";
import type { Request } from "./traffic";

/** A rate counts only if this share of the requests is on time for both limits. */
export const ON_TIME = 0.9;
export const CHUNKS = [256, 512, 1024, 2048, 4096, 8192];

export interface Fleet {
  server: Server;
  servers: number;
  links: Links;
  limits: Limits;
}

export interface Capacity {
  layout: Layout;
  /** Requests a second for the whole fleet; 0 when even a trickle is late. */
  rate: number;
}

const passes = (f: Fleet, layout: Layout, trace: Request[], rate: number) => {
  const { seconds, warmUp } = span(trace, rate, f.limits);
  const allowed = (1 - ON_TIME) * rate * (seconds - warmUp);
  const got = simulate(f.server, layout, f.links, trace, rate, f.limits, { giveUp: allowed });
  // A request that can never fit is late for any layout.
  return got.late + got.tooLarge <= Math.min(allowed, (1 - ON_TIME) * (got.requests.length + got.tooLarge));
};

/** Highest rate within 2%. `atLeast` lets a layout that cannot win drop out after one run. */
export function capacity(f: Fleet, layout: Layout, trace: Request[], atLeast = 0): Capacity {
  if (atLeast && !passes(f, layout, trace, atLeast)) return { layout, rate: 0 };
  let low = atLeast || 0.01, high = low;
  if (!atLeast && !passes(f, layout, trace, low)) return { layout, rate: 0 };
  while (passes(f, layout, trace, (high = low * 2))) { low = high; if (low > 1e4) break; }
  while (high / low > 1.02) {
    const mid = Math.sqrt(low * high);
    if (passes(f, layout, trace, mid)) low = mid; else high = mid;
  }
  return { layout, rate: low };
}

const best = (f: Fleet, layouts: Layout[], trace: Request[]): Capacity =>
  layouts.reduce<Capacity>((top, layout) => {
    const c = capacity(f, layout, trace, top.rate * 1.01);
    return c.rate > top.rate ? c : top;
  }, { layout: layouts[0], rate: 0 });

export const togetherLayouts = (servers: number): Layout[] => CHUNKS.map((chunk) => ({ kind: "together", servers, chunk }));
export const splitLayouts = (servers: number): Layout[] =>
  Array.from({ length: servers - 1 }, (_, i) => ({ kind: "split", prefill: i + 1, decode: servers - i - 1 }));

export interface Answer {
  together: Capacity;
  split: Capacity;
}

export const compare = (f: Fleet, trace: Request[]): Answer => ({
  together: best(f, togetherLayouts(f.servers), trace),
  split: best(f, splitLayouts(f.servers), trace),
});

/**
 * A fleet is built once, so each layout keeps one setting on all traces. Where the traces disagree,
 * the setting with the highest rate over all of them is taken.
 */
export function settle(f: Fleet, traces: Request[][]): Answer[] {
  const each = traces.map((t) => compare(f, t));
  const one = (kind: keyof Answer): Capacity[] => {
    const layouts = [...new Map(each.map((a) => [JSON.stringify(a[kind].layout), a[kind].layout])).values()];
    if (layouts.length === 1) return each.map((a) => a[kind]);
    const sum = (all: Capacity[]) => all.reduce((s, c) => s + c.rate, 0);
    const rate = (l: Layout, i: number): Capacity => {
      const own = each[i][kind];
      if (JSON.stringify(own.layout) === JSON.stringify(l)) return own;
      const near = own.rate ? capacity(f, l, traces[i], own.rate * 0.7) : own; // saves the climb from a trickle
      return near.rate ? near : capacity(f, l, traces[i]);
    };
    return layouts.map((l) => traces.map((_, i) => rate(l, i))).reduce((top, c) => (sum(c) > sum(top) ? c : top));
  };
  const together = one("together"), split = one("split");
  return traces.map((_, i) => ({ together: together[i], split: split[i] }));
}

export interface Verdict {
  choice: "split" | "together" | "neither";
  /** Gain of the split in per cent, once per drawn trace, smallest first. */
  gains: number[];
  best: Answer;
}

/**
 * A split is a second system to run. It has to win by the margin on each of the drawn traces,
 * not once by luck.
 */
export function decide(answers: Answer[], margin: number): Verdict {
  const gains = answers.map(gain).sort((a, b) => a - b);
  const middle = [...answers].sort((a, b) => gain(a) - gain(b))[Math.floor(answers.length / 2)];
  const none = answers.every((a) => a.split.rate === 0 && a.together.rate === 0);
  return { choice: none ? "neither" : gains[0] >= margin ? "split" : "together", gains, best: middle };
}

/** Per cent; Infinity when only the split is on time at all. */
export const gain = (a: Answer) =>
  a.together.rate ? 100 * (a.split.rate / a.together.rate - 1) : a.split.rate ? Infinity : 0;

const at = (sorted: number[], q: number) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] : 0);
const p90 = (values: number[]) => at(values.sort((a, b) => a - b), 0.9);
const mean = (values: number[]) => values.reduce((s, v) => s + v, 0) / (values.length || 1);

export interface Breakdown {
  layout: Layout;
  onTime: number;
  ttft: number;
  tpot: number;
  /** Mean seconds of the time to the first token. */
  queued: number;
  prefilled: number;
  moved: number;
  /** Mean milliseconds per later token: the decode step alone, and the prompts it had to wait for. */
  step: number;
  waited: number;
  /** What the busy time was spent on. */
  prefillBound: Bound;
  decodeBound: Bound;
}
export interface Bound { compute: number; memory: number; between: number }

/** Both layouts at one rate, taken apart. */
export function takeApart(f: Fleet, layout: Layout, trace: Request[], rate: number): Breakdown {
  const o = simulate(f.server, layout, f.links, trace, rate, f.limits);
  const longer = o.requests.filter((r) => r.output > 1);
  const share = (c: Outcome["busy"]["decode"]): Bound => {
    const all = c.seconds || 1;
    return { compute: c.compute / all, memory: c.memory / all, between: c.between / all };
  };
  return {
    layout,
    onTime: o.requests.filter((r) => onTime(r, f.limits)).length / (o.requests.length + o.tooLarge || 1),
    ttft: p90(o.requests.map((r) => r.first - r.arrive)),
    tpot: p90(longer.map((r) => (r.finish - r.first) / (r.output - 1))),
    queued: mean(o.requests.map((r) => r.queued)),
    prefilled: mean(o.requests.map((r) => r.prefilled)),
    moved: mean(o.requests.map((r) => r.moved)),
    step: (1000 * (o.decodeSeconds - o.interference)) / (o.decodeTokens || 1),
    waited: (1000 * o.interference) / (o.decodeTokens || 1),
    prefillBound: share(o.busy.prefill),
    decodeBound: share(o.busy.decode),
  };
}

export interface Drill {
  name: string;
  layout: Layout;
  hit: number;
  again: number;
  tokens: number;
  pause: number;
  after: number;
  settled: number | null;
}

/** One server dies while the fleet runs at a rate both layouts can hold. */
export function drill(f: Fleet, layout: Layout, trace: Request[], rate: number, name: string, role: Failure["role"], down: number, keepCopy: boolean): Drill {
  const { warmUp } = span(trace, rate, f.limits);
  const dies = Math.round(warmUp + 20), seconds = dies + down + 120;
  const o = simulate(f.server, layout, f.links, trace, rate, f.limits, { failure: { role, at: dies, down, keepCopy }, length: { seconds, warmUp } });
  const share = (from: number, to: number) => {
    const some = o.requests.filter((r) => r.arrive >= from && r.arrive < to);
    return some.length ? some.filter((r) => onTime(r, f.limits)).length / some.length : 1;
  };
  let settled: number | null = null;
  // Back to normal: the first moment after which each stretch of ten seconds is on time again.
  for (let t = seconds - 10; t >= dies && share(t, t + 10) >= ON_TIME; t -= 5) settled = Math.max(0, t - dies);
  const hit = o.requests.filter((r) => r.hit);
  return {
    name, layout, hit: hit.length, again: hit.filter((r) => r.hit === "recomputed").length, tokens: o.recomputedTokens,
    pause: hit.reduce((m, r) => Math.max(m, r.pause), 0), after: share(dies, dies + 30), settled,
  };
}
