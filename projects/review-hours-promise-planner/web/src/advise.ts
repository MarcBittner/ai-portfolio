import {
  type Change, DAY_NAMES, DAYS, EVIDENCE_LABEL, type Move, moveKey, PAIR_MINUTES, type Plan,
} from "./model";
import { effort, type Result, simulate } from "./simulate";

export const MAX_MOVES = 4;
/** Search budget in changes scheduled, so a long queue tries fewer plans instead of freezing the page. */
const BUDGET = 500_000;
export const maxPlans = (plan: Plan): number => Math.max(500, Math.floor(BUDGET / Math.max(10, plan.changes.length)));

/** How much a move asks of the team; used only to choose between plans with the same outcome. */
const ASK: Record<Move["kind"], number> = { order: 1, back: 1, hand: 1, stop: 2, pair: 3, hold: 6 };

export type Score = number[];
export const compare = (a: Score, b: Score): number => {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i];
  return 0;
};

function score(plan: Plan, moves: Move[], r: Result, agreed: Set<string>): Score {
  let must = 0, can = 0, late = 0, landing = 0;
  plan.promises.forEach((p, i) => {
    const x = r.promises[i];
    if (!x.kept) { if (p.must) must++; else can++; }
    late += x.late;
    landing += x.lands ?? DAYS;
  });
  // People already told to do something keep doing it unless a change helps.
  const churn = agreed.size ? agreed.size - 2 * moves.filter((m) => agreed.has(moveKey(m))).length : 0;
  // Last tie-break: give the work to whoever approves the least today, so knowledge spreads.
  const owned = moves.reduce((s, m) => {
    const id = m.kind === "pair" ? m.learner : m.kind === "hand" ? m.to : null;
    return s + (id ? plan.people.find((p) => p.id === id)!.owns.length : 0);
  }, 0);
  return [must, can, late, moves.reduce((s, m) => s + ASK[m.kind], 0), churn, landing, owned];
}
const NONE: Set<string> = new Set();
export const scoreOf = (plan: Plan, moves: Move[], agreed = NONE): Score => score(plan, moves, simulate(plan, moves), agreed);

export function candidates(plan: Plan): Move[] {
  const out: Move[] = [{ kind: "order" }];
  for (const c of plan.changes) if (c.missing.length) out.push({ kind: "back", change: c.id });
  for (const r of plan.repairs) for (const p of plan.people) {
    if (p.id !== r.holder && p.minutes > 0) out.push({ kind: "hand", repair: r.id, to: p.id });
  }
  for (const area of plan.areas) {
    const owner = plan.people.filter((p) => p.owns.includes(area)).sort((a, b) => b.minutes - a.minutes)[0];
    if (!owner) continue;
    for (const p of plan.people) {
      if (p.owns.includes(area) || p.minutes === 0) continue;
      const useful = plan.changes.some((c) => c.area === area && c.promise && c.risk !== "high" && c.author !== p.id);
      if (useful) out.push({ kind: "pair", area, learner: p.id, owner: owner.id });
    }
  }
  for (const c of plan.changes) if (!c.promise) out.push({ kind: "stop", change: c.id });
  for (const p of plan.promises) {
    if (!p.must && plan.changes.some((c) => c.promise === p.id)) out.push({ kind: "hold", promise: p.id });
  }
  return out;
}

const pointless = (plan: Plan, m: Move, chosen: Move[]): boolean => chosen.some((x) =>
  (m.kind === "hand" && x.kind === "hand" && x.repair === m.repair)
  || (m.kind === "stop" && x.kind === "back" && x.change === m.change)
  || (m.kind === "hold" && x.kind === "back" && plan.changes.find((c) => c.id === x.change)?.promise === m.promise));

const plansFrom = (n: number): number => {
  let total = 1, c = 1;
  for (let k = 1; k <= MAX_MOVES; k++) { c = (c * (n - k + 1)) / k; total += Math.max(0, c); }
  return total;
};

export interface Shift { promise: string; before: number | null; after: number | null }
export interface Advice {
  moves: Move[]; result: Result; tried: number; exhaustive: boolean;
  /** for each move: the promises that land later if only that move is dropped */
  without: Shift[][];
}

export function advise(plan: Plan, ruledOut: Set<string> = NONE, applied: Move[] = []): Advice {
  const agreed = new Set(applied.map(moveKey));
  let pool = candidates(plan).filter((m) => !ruledOut.has(moveKey(m)));
  let tried = 0, exhaustive = true;
  const limit = maxPlans(plan);
  if (plansFrom(pool.length) > limit) {
    exhaustive = false;
    const ranked = pool.map((m, i) => ({ m, i, s: scoreOf(plan, [m]) }));
    tried += ranked.length;
    // Compare on the outcome alone: a dear move that helps must not lose its place to a cheap one that does not.
    const outcome = (s: Score) => [s[0], s[1], s[2], s[5], s[6]];
    ranked.sort((a, b) => compare(outcome(a.s), outcome(b.s)) || a.i - b.i);
    let keep = pool.length;
    while (plansFrom(keep) > limit) keep--;
    pool = ranked.slice(0, keep).sort((a, b) => a.i - b.i).map((x) => x.m);
  }

  let best: Move[] = [], bestScore = scoreOf(plan, [], agreed);
  tried++;
  const walk = (from: number, chosen: Move[]) => {
    for (let i = from; i < pool.length; i++) {
      if (pointless(plan, pool[i], chosen)) continue;
      const next = [...chosen, pool[i]], s = scoreOf(plan, next, agreed);
      tried++;
      if (compare(s, bestScore) < 0) { best = next; bestScore = s; }
      if (next.length < MAX_MOVES) walk(i + 1, next);
    }
  };
  // Landing dates break ties between plans, but are no reason to act when nothing is late.
  if (bestScore[2] > 0) walk(0, []);

  const result = simulate(plan, best);
  return { moves: best, result, tried, exhaustive, without: best.map((_, k) => shifts(plan, best.filter((__, j) => j !== k), result)) };
}

export function shifts(plan: Plan, moves: Move[], after: Result): Shift[] {
  const before = simulate(plan, moves);
  return plan.promises.flatMap((p, i) => {
    const b = before.promises[i], a = after.promises[i];
    return b.late > a.late || (b.lands ?? DAYS) > (a.lands ?? DAYS) ? [{ promise: p.id, before: b.lands, after: a.lands }] : [];
  });
}

export interface Bottleneck { person: string; need: number; reading: number; repairs: number; pairing: number; have: number; day: number; areas: string[] }

/** The person with the largest gap between promised work only they can do by a date and their hours until then. */
export function bottleneck(plan: Plan, moves: Move[]): Bottleneck | null {
  const held = new Set(moves.flatMap((m) => (m.kind === "hold" ? [m.promise] : [])));
  const back = new Set(moves.flatMap((m) => (m.kind === "back" ? [m.change] : [])));
  const pairs = moves.filter((m) => m.kind === "pair");
  const hand = new Map(moves.flatMap((m) => (m.kind === "hand" ? [[m.repair, m.to] as const] : [])));
  const due = new Map(plan.promises.filter((p) => !held.has(p.id)).map((p) => [p.id, p.due]));
  const only = (c: Change): string | null => {
    const may = plan.people.filter((p) => p.id !== c.author
      && (p.owns.includes(c.area) || (c.risk !== "high" && pairs.some((x) => x.area === c.area && x.learner === p.id))));
    return may.length === 1 ? may[0].id : null;
  };
  let worst: Bottleneck | null = null;
  for (const p of plan.people) for (const day of new Set(due.values())) {
    const mine = plan.changes.filter((c) => c.promise && (due.get(c.promise) ?? DAYS) <= day && only(c) === p.id);
    if (!mine.length) continue;
    const areas = [...new Set(mine.map((c) => c.area))];
    const reading = mine.reduce((s, c) => s + effort(c, plan.bar) * (c.missing.length && !back.has(c.id) ? 1.5 : 1), 0);
    let repairs = 0, pairing = 0;
    for (const r of plan.repairs) if ((hand.get(r.id) ?? r.holder) === p.id) repairs += r.minutes;
    for (const x of pairs) if (x.owner === p.id || x.learner === p.id) pairing += PAIR_MINUTES;
    const need = reading + repairs + pairing;
    const have = Array.from({ length: day + 1 }, (_, d) => (p.away.includes(d) ? 0 : p.minutes)).reduce((a, b) => a + b, 0);
    if (need > have && (!worst || need - have > worst.need - worst.have)) worst = { person: p.id, need, reading, repairs, pairing, have, day, areas };
  }
  return worst;
}

const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

/** Why a promise lands when it does, read from the change that lands last. */
export function whyLate(plan: Plan, moves: Move[], r: Result, promiseId: string): string {
  const name = (id: string) => plan.people.find((p) => p.id === id)?.name ?? id;
  const mine = plan.changes.filter((c) => c.promise === promiseId);
  if (r.promises.find((p) => p.id === promiseId)?.held) return "On hold by your decision.";
  const stuck = mine.find((c) => r.changes.get(c.id)!.blocked);
  if (stuck) {
    const owners = plan.people.filter((p) => p.owns.includes(stuck.area));
    return owners.length
      ? `#${stuck.id} cannot merge: ${name(stuck.author)} wrote it and nobody else may approve ${stuck.area}.`
      : `#${stuck.id} cannot merge: nobody may approve ${stuck.area} yet.`;
  }
  const last = mine.reduce<Change | null>((m, c) =>
    !m || (r.changes.get(c.id)!.lands ?? DAYS) > (r.changes.get(m.id)!.lands ?? DAYS) ? c : m, null);
  if (!last) return "Nothing left to review.";
  const x = r.changes.get(last.id)!, parts: string[] = [];
  const back = moves.some((m) => m.kind === "back" && m.change === last.id);
  if (x.started === null) parts.push("gets no review inside two weeks");
  else {
    const first = back ? last.ready + 1 : last.ready;
    const before = r.blocks.slice(0, r.blocks.findIndex((b) => b.ref === last.id && b.kind === "review"));
    const ahead = new Set(before.filter((b) => b.person === x.reviewer
      && (b.kind === "review" || b.kind === "second")
      && !plan.changes.find((c) => c.id === b.ref)?.promise).map((b) => b.ref));
    if (ahead.size) parts.push(`${name(x.reviewer!)} first reads ${list([...ahead].map((id) => `#${id}`))}, which nobody promised`);
    if (x.started > first) parts.push(`waits until ${DAY_NAMES[x.started]} for ${name(x.reviewer!)}`);
  }
  if (last.missing.length && !back) parts.push(`comes back once for ${list(last.missing.map((e) => EVIDENCE_LABEL[e]))}`);
  const tests = plan.repairs.filter((t) => t.area === last.area && (r.repaired.get(t.id) ?? DAYS) > (x.reviewed ?? DAYS));
  if (tests.length) parts.push(`is held by the flaky test "${tests[0].test}"`);
  if (!parts.length) parts.push(`needs ${Math.round(effort(last, plan.bar) / 6) / 10} h of careful reading`);
  return `#${last.id}: ${parts.join("; ")}.`;
}
