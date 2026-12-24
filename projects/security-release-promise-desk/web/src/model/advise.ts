import { mondayOf, workdays } from "./calendar";
import { applyAll, applyChange } from "./changes";
import { simulate } from "./simulate";
import type { Change, Plan, Run } from "./types";

export interface Allowed { lend: boolean; swap: boolean; stop: boolean; coach: boolean }

export interface Score {
  fixedMissed: number;
  belowFloor: boolean;
  missed: number;
  cost: number;
  lateDays: number;
  /** Working days of stopped work. */
  dropped: number;
  share: number;
}

export interface Option {
  name: string;
  changes: Change[];
  score: Score;
  plan: Plan;
  run: Run;
}

export interface Advice { now: Score; options: Option[]; tried: number; everyPair: boolean }

/** Pairs are tried for at most this many single changes, so a big pasted plan still answers in seconds. */
export const PAIR_LIMIT = 120;
/** Past two changes only the most promising plans are built on, up to this many changes in all. */
const KEEP = 24;
const ALIKE = 3;
export const MOST_CHANGES = 6;

export function shareOf(plan: Plan): number {
  let safe = 0, sum = 0;
  for (const w of plan.work) {
    const days = w.days + w.review - (w.handover ?? 0);
    sum += days;
    if (w.kind === "security" || w.kind === "reliability") safe += days;
  }
  return sum ? (100 * safe) / sum : 100;
}

export function scoreOf(plan: Plan, cost = 0, run: Run = simulate(plan)): Score {
  let fixedMissed = 0, missed = 0, lateDays = 0;
  for (const w of plan.work) {
    const f = run.fates.get(w.id)!;
    if (!f.missed) continue;
    missed++;
    lateDays += f.late;
    if (w.fixed) fixedMissed++;
  }
  missed += plan.stopped.filter((w) => w.due).length;
  const share = shareOf(plan);
  const dropped = plan.stopped.reduce((n, w) => n + w.days + w.review, 0);
  return { fixedMissed, belowFloor: share < plan.rules.floor, missed, cost, lateDays, dropped, share };
}

const teamOf = (plan: Plan, id: string) => plan.people.find((p) => p.id === id)?.team;

export function costOf(plan: Plan, c: Change): number {
  switch (c.type) {
    case "first": case "swap": return 1;
    case "coach": return teamOf(plan, c.person) === teamOf(plan, c.mentor) ? 2 : 3;
    case "owner": return teamOf(plan, c.to) === plan.work.find((x) => x.id === c.id)?.team ? 2 : 3;
    case "stop": return 3;
    default: return 0;
  }
}

/** Below zero when a is better. The order of the lines is the policy. */
export function compare(a: Score, b: Score): number {
  return a.fixedMissed - b.fixedMissed
    || Number(a.belowFloor) - Number(b.belowFloor)
    || a.missed - b.missed
    || a.cost - b.cost
    || a.lateDays - b.lateDays
    || a.dropped - b.dropped;
}

const betterOutcome = (a: Score, b: Score) => compare({ ...a, cost: 0, lateDays: 0, dropped: 0 }, { ...b, cost: 0, lateDays: 0, dropped: 0 }) < 0;

export function candidates(plan: Plan, allowed: Allowed): Change[] {
  const list: Change[] = [];
  const weeks = new Set(workdays(plan.rules).map(mondayOf));
  for (const w of plan.work) {
    list.push({ type: "first", id: w.id });
    for (const p of plan.people) {
      if (allowed.lend || p.team === w.team) list.push({ type: "owner", id: w.id, to: p.id });
    }
    if (allowed.stop) list.push({ type: "stop", id: w.id });
  }
  if (allowed.swap) {
    plan.people.forEach((a, i) => plan.people.slice(i + 1).forEach((b) => {
      for (const weekA of a.onCall) for (const weekB of b.onCall) {
        if (weeks.has(weekA) && weeks.has(weekB)) list.push({ type: "swap", a: a.id, weekA, b: b.id, weekB });
      }
    }));
  }
  if (allowed.coach) {
    const areas = [...new Set(plan.work.map((w) => w.area))];
    for (const area of areas) for (const mentor of plan.people) for (const person of plan.people) {
      if (allowed.lend || person.team === mentor.team) list.push({ type: "coach", person: person.id, mentor: mentor.id, area });
    }
  }
  return list.filter((c) => applyChange(plan, c));
}

/** The same for two lists that give the same plan. Only new places in the order and new owners depend on their order. */
function keyOf(changes: Change[]): string {
  const ordered = (c: Change) => c.type === "first" || c.type === "owner";
  const text = (c: Change) => JSON.stringify(c);
  return [...changes.filter(ordered).map(text), ...changes.filter((c) => !ordered(c)).map(text).sort()].join();
}

/** The best of a list, with at most a few that stop the same work, so that near copies do not push out other ways. */
function pick(list: Tried[], by: (a: Tried, b: Tried) => number): Tried[] {
  const like = new Map<string, number>();
  const out: Tried[] = [];
  for (const t of [...list].sort(by)) {
    const stops = t.plan.stopped.map((w) => w.id).sort().join();
    const n = like.get(stops) ?? 0;
    if (stops && n >= ALIKE) continue;
    like.set(stops, n + 1);
    out.push(t);
    if (out.length === KEEP) break;
  }
  return out;
}

interface Tried { changes: Change[]; plan: Plan; score: Score }

/** Tries single changes, then pairs, then builds further on the best of them. */
export function advise(plan: Plan, allowed: Allowed): Advice {
  const now = scoreOf(plan);
  let singles: Tried[] = [];
  const known = new Set<string>();
  const evaluate = (from: Tried, c: Change): Tried | null => {
    const key = keyOf([...from.changes, c]);
    if (known.has(key)) return null;
    known.add(key);
    const next = applyChange(from.plan, c);
    if (!next) return null;
    return { changes: [...from.changes, c], plan: next, score: scoreOf(next, from.score.cost + costOf(from.plan, c)) };
  };
  const start: Tried = { changes: [], plan, score: now };
  for (const c of candidates(plan, allowed)) {
    const t = evaluate(start, c);
    if (t) singles.push(t);
  }
  const all = [...singles];
  const everyPair = singles.length <= PAIR_LIMIT;
  if (!everyPair) singles = [...singles].sort((a, b) => compare(a.score, b.score)).slice(0, PAIR_LIMIT);

  const pairs: Tried[] = [];
  singles.forEach((a, i) => singles.forEach((b, j) => {
    // Two "first" changes give two different orders, so both are tried. Other pairs are tried one way round.
    const order = a.changes[0].type === "first" && b.changes[0].type === "first";
    if (i === j || (!order && j < i)) return;
    const t = evaluate(a, b.changes[0]);
    if (t) pairs.push(t);
  }));
  all.push(...pairs);

  // Holding the floor can take several stops, and none of them shows a gain until the last. So the best plans are
  // also ranked by the share they have reached: with broken promises counted first, with one more broken allowed, and
  // without counting them.
  let fewest = 0;
  const overOne = (t: Tried) => Math.max(0, t.score.missed - fewest - 1);
  const keepers = [
    (a: Tried, b: Tried) => compare(a.score, b.score),
    (a: Tried, b: Tried) => a.score.fixedMissed - b.score.fixedMissed || a.score.missed - b.score.missed
      || b.score.share - a.score.share || compare(a.score, b.score),
    (a: Tried, b: Tried) => a.score.fixedMissed - b.score.fixedMissed || overOne(a) - overOne(b)
      || b.score.share - a.score.share || compare(a.score, b.score),
    (a: Tried, b: Tried) => a.score.fixedMissed - b.score.fixedMissed || b.score.share - a.score.share || compare(a.score, b.score),
  ];
  const lost = plan.work.filter((w) => hopeless(plan, w.id)).length + plan.stopped.filter((w) => w.due).length;
  let level = pairs;
  for (let n = 3; n <= MOST_CHANGES && level.length; n++) {
    level.sort((a, b) => compare(a.score, b.score));
    if (level[0].score.missed <= lost && !level[0].score.belowFloor) break;
    const rankings = level[0].score.belowFloor || level[0].score.share < plan.rules.floor + 1 ? keepers : keepers.slice(0, 1);
    fewest = Math.min(...level.filter((t) => t.score.fixedMissed === level[0].score.fixedMissed).map((t) => t.score.missed));
    const base = new Set(rankings.flatMap((by) => pick(level, by)));
    level = [];
    for (const p of base) for (const s of singles) {
      const t = evaluate(p, s.changes[0]);
      if (t) level.push(t);
    }
    all.push(...level);
  }

  const good = all.filter((t) => betterOutcome(t.score, now)).sort((a, b) => compare(a.score, b.score));
  const options: Option[] = [];
  const seen = new Set<string>();
  const add = (name: string, t: Tried | undefined) => {
    if (!t) return;
    const key = keyOf(t.changes);
    if (seen.has(key)) return;
    seen.add(key);
    options.push({ name, ...t, run: simulate(t.plan) });
  };
  const without = (...types: Change["type"][]) => good.find((t) => !t.changes.some((c) => types.includes(c.type)));
  add("Keeps the most", good[0]);
  add("One change only", good.find((t) => t.changes.length === 1));
  add("Nothing stopped", without("stop"));
  add("On-call weeks and owners stay", without("swap", "owner"));
  return { now, options: options.slice(0, 3), tried: all.length, everyPair };
}

/** True when a promise is missed even with nothing else to do, nobody on call or away, and anyone free to approve. */
export function hopeless(plan: Plan, id: string): boolean {
  const keep = new Set<string>();
  for (let at = plan.work.find((w) => w.id === id); at && !keep.has(at.id); at = plan.work.find((w) => w.id === at!.after)) keep.add(at.id);
  const people = plan.people.map((p) => ({ ...p, onCall: [], away: [], approves: plan.work.map((w) => w.area) }));
  // A spare approver, so that a team of one is not mistaken for a hopeless date.
  people.push({ ...people[0], id: " spare", writes: [] });
  const best = simulate({ ...plan, people, coaching: [], work: plan.work.filter((w) => keep.has(w.id)) });
  return best.fates.get(id)!.missed;
}

/** What each change in a set is for: the promises that are missed when that one is left out. */
export function neededFor(plan: Plan, changes: Change[]): { missed: string[]; belowFloor: boolean }[] {
  const full = applyAll(plan, changes);
  const kept = simulate(full);
  return changes.map((_, i) => {
    const less = applyAll(plan, changes.filter((_, j) => j !== i));
    const run = simulate(less);
    const missed = less.work.filter((w) => run.fates.get(w.id)!.missed && kept.fates.get(w.id)?.missed === false).map((w) => w.id);
    return { missed, belowFloor: shareOf(less) < plan.rules.floor && shareOf(full) >= plan.rules.floor };
  });
}

export interface Attempt { change: Change; arrives: number | null; helps: boolean; breaks: string[] }

/** Every single change that touches one promise: its place, its owner, its approver. */
export function tryFor(plan: Plan, id: string, allowed: Allowed): Attempt[] {
  const w = plan.work.find((x) => x.id === id);
  if (!w) return [];
  const before = simulate(plan);
  const approvers = plan.people.filter((p) => p.approves.includes(w.area)).map((p) => p.id);
  const touches = (c: Change) =>
    c.type === "first" || c.type === "owner" ? c.id === id
      : c.type === "coach" ? c.area === w.area
        : c.type === "swap" ? [c.a, c.b].some((p) => p === w.owner || approvers.includes(p)) : false;
  const tries = candidates(plan, allowed).filter(touches).map((change): Attempt => {
    const run = simulate(applyChange(plan, change)!);
    const f = run.fates.get(id)!;
    const breaks = plan.work.filter((x) => run.fates.get(x.id)!.missed && !before.fates.get(x.id)!.missed).map((x) => x.id);
    return { change, arrives: f.arrives, helps: w.due ? !f.missed : f.arrives !== null, breaks };
  });
  const far = (a: Attempt) => a.arrives ?? 1e6;
  tries.sort((a, b) => far(a) - far(b) || a.breaks.length - b.breaks.length);
  // One line per kind of change and person is enough: the best week to swap stands for the others.
  const seen = new Set<string>();
  return tries.filter(({ change: c }) => {
    const key = c.type === "swap" ? "swap" : c.type === "coach" ? `coach ${c.person}` : c.type === "owner" ? `owner ${c.to}` : c.type;
    return !seen.has(key) && seen.add(key);
  });
}
