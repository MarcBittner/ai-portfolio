/** Which work fits the quarter, and which plan is best. All subsets are tried, so "best" is not an estimate. */
import { type Effect, type Load, type Platform, effective, reachedAfter } from "./delivery";

export const SKILLS = ["backend", "cloud", "mobile", "qa"] as const;
export type Skill = (typeof SKILLS)[number];
export type Weeks = Record<Skill, number>;
export interface Item { id: string; name: string; value: number; signed: boolean; weeks: Weeks; cost: number; effect: Effect }
export interface Member { name: string; skill: Skill; weeks: number }
export interface Day extends Load { id: string; name: string }
export interface Quarter {
  platform: Platform; items: Item[]; team: Member[]; days: Day[];
  share: number; minutes: number; // the promise: this share of people within this many minutes
  support: number; // percent of every week that goes to support and incidents
  contractorWeeks: number; contractorCost: number; hireWeeks: number; hireCost: number;
}
export interface Judged { broken: number; times: (number | null)[]; signedKept: number; value: number; cost: number; weeksUsed: number }
export interface Option { kind: "contractor" | "hire"; skill: Skill; cost: number; brings: string[]; drops: string[]; fixes: number; signed: number; gain: number; net: number }

export const MAX_ITEMS = 16;
export const MAX_EFFECTS = 8;

export function capacity(q: Quarter): Weeks {
  const out: Weeks = { backend: 0, cloud: 0, mobile: 0, qa: 0 };
  for (const m of q.team) out[m.skill] += (m.weeks * (100 - q.support)) / 100;
  return out;
}

export function used(q: Quarter, ids: string[]): Weeks {
  const out: Weeks = { backend: 0, cloud: 0, mobile: 0, qa: 0 };
  for (const i of q.items) if (ids.includes(i.id)) for (const s of SKILLS) out[s] += i.weeks[s];
  return out;
}

export function fits(q: Quarter, ids: string[]): boolean {
  const have = capacity(q), need = used(q, ids);
  return SKILLS.every((s) => need[s] <= have[s] + 1e-9);
}

export function platformWith(q: Quarter, ids: string[]): Platform {
  return effective(q.platform, q.items.filter((i) => ids.includes(i.id)).map((i) => i.effect));
}

export const kept = (q: Quarter, seconds: number | null) => seconds !== null && seconds <= q.minutes * 60;

export function judge(q: Quarter, ids: string[]): Judged {
  const p = platformWith(q, ids);
  const times = q.days.map((d) => reachedAfter(p, d, q.share / 100));
  const chosen = q.items.filter((i) => ids.includes(i.id));
  const sum = (f: (i: Item) => number) => chosen.reduce((s, i) => s + f(i), 0);
  return {
    times, broken: times.filter((t) => !kept(q, t)).length, signedKept: chosen.filter((i) => i.signed).length,
    value: sum((i) => i.value), cost: sum((i) => i.cost), weeksUsed: sum((i) => SKILLS.reduce((s, k) => s + i.weeks[k], 0)),
  };
}

export const isWork = (i: Item) => Object.keys(i.effect).length > 0;

/**
 * Order: fewest bad days that break the promise, then most signed contracts, then most revenue after costs, then least work.
 * `seen` keeps the number of broken days per set of platform work, so that a second search on the same platform is quick.
 */
export function best(q: Quarter, seen = new Map<number, number>()): string[] {
  const have = capacity(q), n = q.items.length, size = 1 << n;
  const effects = q.items.reduce((m, i, k) => (isWork(i) ? m | (1 << k) : m), 0);
  // One column per sum. Each subset is a smaller subset plus one item, so nothing is added twice.
  const parts = [...SKILLS.map((s) => (i: Item) => i.weeks[s]), (i: Item) => (i.signed ? 1 : 0), (i: Item) => i.value - i.cost];
  const sums = parts.map((f) => {
    const col = new Float64Array(size), one = q.items.map(f);
    for (let m = 1; m < size; m++) col[m] = col[m & (m - 1)] + one[31 - Math.clz32(m & -m)];
    return col;
  });
  let top = 0, score = [-Infinity, 0, 0, 0];
  for (let m = 0; m < size; m++) {
    if (SKILLS.some((s, k) => sums[k][m] > have[s] + 1e-9)) continue;
    const e = m & effects;
    if (!seen.has(e)) seen.set(e, judge(q, q.items.filter((_, k) => e & (1 << k)).map((i) => i.id)).broken);
    const mine = [-seen.get(e)!, sums[4][m], sums[5][m], -(sums[0][m] + sums[1][m] + sums[2][m] + sums[3][m])];
    const k = mine.findIndex((v, i) => Math.abs(v - score[i]) > 1e-9);
    if (k >= 0 && mine[k] > score[k]) { top = m; score = mine; }
  }
  return q.items.filter((_, k) => top & (1 << k)).map((i) => i.id);
}

/** For each piece of platform work: how many bad days it saves alone, and which the plan loses without it. */
export function worth(q: Quarter, plan: string[]): { item: Item; alone: number; inPlan: boolean; without: string[] }[] {
  const none = judge(q, []).broken;
  const now = judge(q, plan).times;
  return q.items.filter(isWork).map((item) => {
    const then = judge(q, plan.filter((i) => i !== item.id)).times;
    return { item, alone: none - judge(q, [item.id]).broken, inPlan: plan.includes(item.id),
      without: q.days.filter((_, k) => kept(q, now[k]) && !kept(q, then[k])).map((d) => d.name) };
  });
}

/** One more person, for each skill and kind: the quarter is planned again and compared. Sorted by the same order as the plan. */
export function options(q: Quarter): Option[] {
  const seen = new Map<number, number>();
  const now = best(q, seen), before = judge(q, now);
  return SKILLS.flatMap((skill) => (["contractor", "hire"] as const).map((kind) => {
    // The weeks are net: support work is not taken off a newcomer.
    const weeks = (kind === "contractor" ? q.contractorWeeks : q.hireWeeks) / ((100 - q.support) / 100);
    const then = { ...q, team: [...q.team, { name: "new", skill, weeks }] };
    const ids = best(then, seen), after = judge(then, ids);
    const cost = kind === "contractor" ? q.contractorCost : q.hireCost;
    const gain = after.value - after.cost - (before.value - before.cost);
    return { kind, skill, cost, gain, net: gain - cost, fixes: before.broken - after.broken, signed: after.signedKept - before.signedKept,
      brings: ids.filter((i) => !now.includes(i)), drops: now.filter((i) => !ids.includes(i)) };
  })).sort((a, b) => b.fixes - a.fixes || b.signed - a.signed || b.net - a.net);
}
