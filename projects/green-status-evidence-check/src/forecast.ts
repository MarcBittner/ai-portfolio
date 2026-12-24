import { AS_OF, addDays } from "./data.js";
import type { Item, Milestone, Plan, Verdict } from "./types.js";

const RUNS = 4000;

/** Points closed in each of the eight weeks before AS_OF, oldest first. */
export function weeklyPoints(m: Milestone): number[] {
  const weeks = new Array<number>(8).fill(0);
  for (const t of m.tickets) {
    const ago = Math.ceil((Date.parse(AS_OF) - Date.parse(t.done)) / (7 * 86_400_000));
    if (ago >= 1 && ago <= 8) weeks[8 - ago] += t.points;
  }
  return weeks;
}

export function plannedItems(m: Milestone, changes: string[]): Item[] {
  return m.items.flatMap((i) => {
    if (!changes.includes(i.id)) return [i];
    return i.lean ? [{ ...i, ...i.lean, platform: false }] : [];
  });
}

export const platformDate = (m: Milestone, plan: Plan) =>
  m.platform && (plan.platformSlipped ? m.platform.slipped : m.platform.promised);

// Fixed seed: the same records and plan must always give the same dates.
function random(seed: number): () => number {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

export interface Forecast { p50: string; p85: string; chance: number; verdict: Verdict }

// The same milestone and plan always give the same answer, and there are few allowed plans, so each is run once.
const seen = new WeakMap<Milestone, Map<string, Forecast>>();

export function forecast(m: Milestone, plan: Plan): Forecast {
  const key = `${plan.platformSlipped}:${[...plan.changes].sort().join()}`;
  const known = seen.get(m) ?? new Map<string, Forecast>();
  seen.set(m, known);
  if (!known.has(key)) known.set(key, simulate(m, plan));
  return known.get(key)!;
}

function simulate(m: Milestone, plan: Plan): Forecast {
  const history = weeklyPoints(m);
  const items = plannedItems(m, plan.changes);
  const ready = platformDate(m, plan);
  const next = random(7);
  const finishes: string[] = [];
  for (let run = 0; run < RUNS; run++) {
    const left = new Map(items.map((i) => [i.id, i.points]));
    let week = 0;
    while (week < 104 && [...left.values()].some((p) => p > 0)) {
      const starts = addDays(AS_OF, 7 * week++);
      let capacity = history[Math.floor(next() * history.length)];
      for (const i of items) {
        if (i.platform && ready && starts < ready) continue;
        if (i.needs.some((n) => (left.get(n) ?? 0) > 0)) continue;
        const spent = Math.min(capacity, left.get(i.id)!);
        left.set(i.id, left.get(i.id)! - spent);
        capacity -= spent;
      }
    }
    finishes.push(addDays(AS_OF, 7 * (week - 1) + 4));
  }
  finishes.sort();
  const p50 = finishes[Math.ceil(RUNS * 0.5) - 1];
  const p85 = finishes[Math.ceil(RUNS * 0.85) - 1];
  return {
    p50,
    p85,
    // Rounded down, so that "85 in 100" is never shown for a plan that falls just short of it.
    chance: Math.floor((100 * finishes.filter((f) => f <= m.date).length) / RUNS),
    verdict: p85 <= m.date ? "on_track" : p50 <= m.date ? "at_risk" : "miss",
  };
}

/** Points of the planned work that cannot start before the platform date. */
export function waitingPoints(m: Milestone, plan: Plan): number {
  const items = plannedItems(m, plan.changes);
  const waits = (i: Item): boolean => i.platform === true || i.needs.some((n) => items.some((d) => d.id === n && waits(d)));
  return items.filter(waits).reduce((sum, i) => sum + i.points, 0);
}
