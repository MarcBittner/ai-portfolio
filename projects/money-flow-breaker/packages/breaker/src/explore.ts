import { breaksAt, caseId, runCase, summary } from './engine.js';
import type { Case } from './engine.js';
import type { Break, CaseResult, Flow, Point, RunResult, Verdict } from './types.js';

export interface Progress {
  done: number;
  total: number;
  wrong: number;
  runsPerSecond: number;
}
export interface ExploreOptions {
  pairs?: boolean;
  /** Runs at the same time. */
  parallel?: number;
  signal?: AbortSignal;
  onProgress?: (p: Progress) => void;
  /** Run only a share of the pairs: part `index` of `of`. */
  part?: { index: number; of: number };
}
export interface Exploration {
  flow: string;
  rows: { id: string; title: string }[];
  /** The recorded runs without a break, one for each scenario. */
  noBreak: CaseResult[];
  cases: CaseResult[];
  wrong: number;
  pairs: { cases: number; wrong: number; asks: number } | null;
  /** The smallest failing cases: a pair is listed only when neither of its breaks fails alone. */
  smallest: CaseResult[];
  runs: number;
  ms: number;
  runsPerSecond: number;
}

export const isWrong = (v: Verdict) => v !== 'fine' && v !== 'asks a person';

export async function pool<T, R>(items: T[], parallel: number, signal: AbortSignal | undefined, work: (item: T) => Promise<R>): Promise<R[]> {
  const out: R[] = new Array(items.length);
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(parallel, items.length) }, async () => {
      while (next < items.length) {
        signal?.throwIfAborted();
        const i = next++;
        out[i] = await work(items[i]!);
      }
    }),
  );
  return out;
}

const breaksOf = (points: Point[]) => points.flatMap(breaksAt);
const positionOf = (points: Point[], b: Break) => points.findIndex((p) => p.name === b.point && p.nth === b.nth && breaksAt(p).some((x) => x.kind === b.kind));

export async function explore(flow: Flow, options: ExploreOptions = {}): Promise<Exploration> {
  const { parallel = 4, signal, onProgress } = options;
  const scenarios = flow.scenarios ?? ['main'];
  const started = performance.now();
  let runs = 0;
  let done = 0;
  let total = 0;
  let wrong = 0;
  const speed = () => runs / Math.max(0.001, (performance.now() - started) / 1000);
  const tell = () => onProgress?.({ done, total, wrong, runsPerSecond: speed() });
  const run = async (c: Case) => {
    const r = await runCase(flow, c);
    runs++;
    return r;
  };

  const recorded = await pool(scenarios, parallel, signal, (scenario) => run({ scenario, breaks: [] }));

  // A break before the scenarios part ways is the same case in each, so it is counted once.
  const seen = new Set<string>();
  const singles: Case[] = [];
  const repeated: Case[] = [];
  for (const r of recorded) {
    for (const b of breaksOf(r.points)) {
      const key = caseId({ scenario: '', breaks: [b] });
      (seen.has(key) ? repeated : singles).push({ scenario: r.scenario, breaks: [b] });
      seen.add(key);
    }
  }
  const oneResult = async (c: Case) => {
    const r = await run(c);
    done++;
    if (isWrong(r.verdict)) wrong++;
    tell();
    return r;
  };
  total = singles.length;
  const firsts = await pool(singles, parallel, signal, oneResult);
  const alone = new Map<string, Promise<RunResult>>(firsts.map((r) => [r.id, Promise.resolve(r)]));
  const cases = firsts.map(summary);
  const smallest = cases.filter((c) => isWrong(c.verdict));

  let pairs: Exploration['pairs'] = null;
  if (options.pairs) {
    const again = await pool(repeated, parallel, signal, run);
    for (const r of again) alone.set(r.id, Promise.resolve(r));
    smallest.push(...again.filter((r) => isWrong(r.verdict) && !smallest.some((s) => caseId({ scenario: '', breaks: s.breaks }) === caseId({ scenario: '', breaks: r.breaks }))).map(summary));
    // The second break is chosen from the record of the run that already has the first one,
    // so steps that exist only because something broke are broken too.
    const seenPairs = new Set<string>();
    const todo: Case[] = [];
    for (const first of [...firsts, ...again]) {
      const a = first.breaks[0]!;
      const at = positionOf(first.points, a);
      for (const b of breaksOf(first.points.slice(at + 1))) {
        const key = caseId({ scenario: '', breaks: [a, b] });
        if (seenPairs.has(key)) continue;
        seenPairs.add(key);
        todo.push({ scenario: first.scenario, breaks: [a, b] });
      }
    }
    const { index, of } = options.part ?? { index: 0, of: 1 };
    const mine = todo.filter((_, i) => i % of === index);
    pairs = { cases: mine.length, wrong: 0, asks: 0 };
    done = 0;
    wrong = 0;
    total = mine.length;
    tell();
    const small = new Map(smallest.map((c) => [c.id, c]));
    await pool(mine, parallel, signal, async (c) => {
      const r = await run(c);
      done++;
      if (r.verdict === 'asks a person') pairs!.asks++;
      if (isWrong(r.verdict)) {
        wrong++;
        pairs!.wrong++;
        const least = await shrink(r, alone, run);
        small.set(least.id, summary(least));
      }
      tell();
    });
    smallest.splice(0, smallest.length, ...small.values());
  }
  const ms = performance.now() - started;
  return {
    flow: flow.name,
    rows: flow.rows ?? [...new Set(cases.flatMap((c) => c.breaks.map((b) => b.point.split('/')[0]!)))].map((id) => ({ id, title: id })),
    noBreak: recorded.map(summary),
    cases,
    wrong: cases.filter((c) => isWrong(c.verdict)).length,
    pairs,
    smallest,
    runs,
    ms: Math.round(ms),
    runsPerSecond: Math.round(speed()),
  };
}

/** Take each break out in turn. If the run still fails with less, that is the case to report. */
async function shrink(r: RunResult, alone: Map<string, Promise<RunResult>>, run: (c: Case) => Promise<RunResult>): Promise<RunResult> {
  // Without the other break, "the second time" may be the first time.
  const candidates = r.breaks.flatMap((b) => Array.from({ length: b.nth }, (_, i) => ({ ...b, nth: b.nth - i })));
  for (const b of candidates) {
    const c = { scenario: r.scenario, breaks: [b] };
    const id = caseId(c);
    let one = alone.get(id);
    if (!one) alone.set(id, (one = run(c)));
    const result = await one;
    if (result.reached && isWrong(result.verdict)) return result;
  }
  return r;
}
