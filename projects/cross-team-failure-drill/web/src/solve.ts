import type { Call, Design, Service } from "./design";
import { compile, hopRow, leafTable, serviceRow, usable, type Drill, type Model, type Out } from "./engine";
import { findings, review, roomFor, secs } from "./rules";

export const EFFORT = { setting: 1, key: 2, fallback: 4, team: 2 };
export const NODE_LIMIT = 100_000;

export interface Change { team: string; service: string; to: string; what: string[]; before: Call; after: Call; effort: number; without: string }
export interface Plan { changes: Change[]; teams: string[]; effort: number; worst: number; design: Design }
export interface Goal {
  frozen?: string[];
  /** Find the shortest wait, whatever the work. The promise is then not a rule. */
  fastest?: boolean;
  /** Judge only this drill, next to the slow normal day. */
  only?: Drill;
}

/** `left` counts calls that can go on working after their caller has given up. */
interface Option { call: Call; row: Out[]; effort: number; left: number }

export function callEffort(a: Call, b: Call): number {
  return (a.timeout_ms !== b.timeout_ms || a.attempts !== b.attempts ? EFFORT.setting : 0)
    + (a.forwards_key !== b.forwards_key ? EFFORT.key : 0) + (a.fallback?.live !== b.fallback?.live ? EFFORT.fallback : 0);
}

/** True when `a` costs no more work and is at least as good as `b` in every drill, so `b` can never win. */
function beats(a: Option, b: Option, effort: boolean): boolean {
  if (effort && (a.effort > b.effort || a.left > b.left)) return false;
  for (let k = 0; k < a.row.length; k++) {
    const x = a.row[k], y = b.row[k];
    if ((x.st === 2) !== (y.st === 2) || x.st > y.st || x.dur > y.dur) return false;
    for (let i = 0; i < x.calls.length; i++) if (x.calls[i] > y.calls[i] || x.fresh[i] > y.fresh[i] || x.same[i] + x.fresh[i] > y.same[i] + y.fresh[i]) return false;
  }
  return true;
}

function best(options: Option[], effort: boolean): Option[] {
  const kept: Option[] = [];
  for (const o of options.sort((a, b) => a.effort - b.effort || a.left - b.left)) {
    if (kept.some((k) => beats(k, o, effort))) continue;
    for (let i = kept.length - 1; i >= 0; i--) if (beats(o, kept[i], effort)) kept.splice(i, 1);
    kept.push(o);
  }
  return kept;
}

/**
 * Timeouts worth trying: just enough for each finite time the callee can take, in steps of 100 ms.
 * Anything between two of them cuts off the same answers and only waits longer.
 */
function hopOptions(m: Model, s: Service, i: number, table: Map<string, Out[]>, frozen: boolean, effort: boolean): Option[] {
  const c = s.calls[i], callee = table.get(c.to)!, needs = roomFor(callee[0].dur);
  const make = (call: Call): Option => ({ call, row: hopRow(m, s, i, call, table), effort: callEffort(c, call), left: m.services.get(c.to)!.calls.length && callee.some((o) => o.dur > call.timeout_ms) ? 1 : 0 });
  if (frozen) return c.timeout_ms >= needs ? [make(c)] : [];
  const times = new Set([c.timeout_ms, needs]);
  for (const o of callee) if (o.dur < Infinity) times.add(Math.ceil(o.dur / 100) * 100);
  const options: Option[] = [];
  const canFallBack = !!c.fallback && !c.fallback.live && usable({ ...c, fallback: { ...c.fallback, live: true } }, m.design.journey.eval_floor_pct);
  for (const timeout_ms of times) {
    if (timeout_ms < needs) continue;
    for (let attempts = 1; attempts <= Math.max(2, c.attempts); attempts++)
      for (const forwards_key of c.forwards_key ? [true] : [false, true])
        for (const live of canFallBack ? [false, true] : [null]) {
          // A call that never retried has no pause set. A retry without one would arrive in step with everyone else's.
          const backoff_ms = attempts > c.attempts && !c.backoff_ms ? 200 : c.backoff_ms;
          options.push(make({ ...c, timeout_ms, attempts, forwards_key, backoff_ms, fallback: live === null ? c.fallback : { ...c.fallback!, live } }));
        }
  }
  return best(options, effort);
}

const withCalls = (d: Design, chosen: Map<string, Call[]>): Design =>
  ({ ...d, services: d.services.map((s) => (chosen.has(s.name) ? { ...s, calls: chosen.get(s.name)! } : s)) });

/**
 * The least work that passes every drill; among equals, the one that leaves the fewest calls
 * running unattended, then the shortest worst wait. With `fastest`, the shortest wait whatever the work.
 */
export function search(design: Design, goal: Goal = {}): { plan: Plan | null; complete: boolean } {
  const m = compile(design), frozen = new Set(goal.frozen ?? []), byEffort = !goal.fastest;
  const table = leafTable(m), chosen = new Map<string, Call[]>();
  type Found = { effort: number; left: number; worst: number; calls: Map<string, Call[]> };
  let top: Found | null = null, nodes = 0;

  const judged = (d: Drill) => !goal.only || d.mode === "healthy" || (d.leaf === goal.only.leaf && d.mode === goal.only.mode);
  const better = (effort: number, left: number, worst: number) =>
    !top || (byEffort ? effort - top.effort || left - top.left || worst - top.worst : worst - top.worst) < 0;

  const walk = (depth: number, effort: number, left: number, teams: Set<string>): void => {
    if (byEffort && top && effort > top.effort) return;
    if (nodes >= NODE_LIMIT) return;
    if (depth === m.order.length) {
      const rows = table.get(design.journey.entry)!;
      if (m.drills.some((d, k) => judged(d) && findings(m, d, rows[k], rows[0], goal.fastest ? "promise" : undefined).length)) return;
      const worst = Math.max(...rows.map((r) => r.dur));
      if (better(effort, left, worst)) top = { effort, left, worst, calls: new Map(chosen) };
      return;
    }
    const s = m.order[depth];
    const perHop = s.calls.map((_, i) => hopOptions(m, s, i, table, frozen.has(s.team), byEffort));
    let combos: { calls: Call[]; rows: Out[][]; effort: number; left: number }[] = [{ calls: [], rows: [], effort: 0, left: 0 }];
    for (const options of perHop) combos = combos.flatMap((x) => options.map((o) => ({ calls: [...x.calls, o.call], rows: [...x.rows, o.row], effort: x.effort + o.effort, left: x.left + o.left })));
    nodes += combos.length;
    const outs = combos.map((x) => ({ call: x.calls[0], calls: x.calls, row: serviceRow(m, s, x.rows), effort: x.effort, left: x.left }));
    for (const o of best(outs, byEffort) as typeof outs) {
      const joins = o.effort > 0 && !teams.has(s.team);
      table.set(s.name, o.row);
      chosen.set(s.name, o.calls);
      walk(depth + 1, effort + o.effort + (joins ? EFFORT.team : 0), left + o.left, joins ? new Set([...teams, s.team]) : teams);
    }
    table.delete(s.name);
    chosen.delete(s.name);
  };
  walk(0, 0, 0, new Set());
  const found = top as Found | null;
  return { plan: found && describe(design, withCalls(design, found.calls), found.effort, found.worst), complete: nodes < NODE_LIMIT };
}

export const solve = (design: Design, goal: Goal = {}): Plan | null => search(design, goal).plan;

export function wording(a: Call, b: Call): string[] {
  const out: string[] = [];
  if (a.attempts !== b.attempts) out.push(`tries ${a.attempts} to ${b.attempts}`);
  if (a.timeout_ms !== b.timeout_ms) out.push(`timeout ${secs(a.timeout_ms)} to ${secs(b.timeout_ms)}`);
  if (a.forwards_key !== b.forwards_key) out.push(b.forwards_key ? "send the same request key on every try" : "stop sending the request key");
  if (a.fallback?.live !== b.fallback?.live) out.push(b.fallback?.live ? `build the fallback: ${b.fallback.gives}` : "remove the fallback");
  return out;
}

/** "when x stops answering, the customer ...": a finding that can follow other words. */
export function sentence(d: Drill, finding: string): string {
  const rest = finding.replace(/^(The|A|One) /, (w) => w.toLowerCase());
  return `${d.mode === "healthy" ? "on a slow normal day" : `when ${drillName(d.leaf, d.mode)}`}, ${rest}`;
}

export const drillName = (leaf: string, mode: string) =>
  mode === "healthy" ? "A slow normal day" : `${leaf} ${mode === "blip" ? "fails once" : mode === "error" ? "refuses every call" : "stops answering"}`;

function describe(before: Design, after: Design, effort: number, worst: number): Plan {
  const changes: Change[] = [];
  before.services.forEach((s, si) => s.calls.forEach((c, ci) => {
    const next = after.services[si].calls[ci], what = wording(c, next);
    if (!what.length) return;
    const undone = { ...after, services: after.services.map((x, i) => (i === si ? { ...x, calls: x.calls.map((y, k) => (k === ci ? c : y)) } : x)) };
    const broken = review(undone).results.find((r) => r.findings.length);
    changes.push({
      team: s.team, service: s.name, to: c.to, what, before: c, after: next, effort: callEffort(c, next),
      without: broken ? sentence(broken.drill, broken.findings[0].text) : "no drill fails",
    });
  }));
  return { changes, teams: [...new Set(changes.map((c) => c.team))], effort, worst, design: after };
}

export interface Advice { plan: Plan | null; nearest: Plan | null; stuck: Drill[]; complete: boolean }

/** A plan or, when there is none, the shortest promise that could be kept, or else the drills nobody left can fix. */
export function advise(design: Design, frozen: string[]): Advice {
  const none = { plan: null, nearest: null, stuck: [] };
  const first = search(design, { frozen });
  if (first.plan) return { ...none, plan: first.plan, complete: first.complete };
  if (!first.complete) return { ...none, complete: false };
  const fast = search(design, { frozen, fastest: true });
  if (fast.plan) {
    const promise_ms = Math.ceil(fast.plan.worst / 100) * 100;
    const nearest = search({ ...design, journey: { ...design.journey, promise_ms } }, { frozen });
    return { ...none, nearest: nearest.plan ?? fast.plan, complete: fast.complete && nearest.complete };
  }
  if (!fast.complete) return { ...none, complete: false };
  const each = compile(design).drills.map((only) => ({ only, r: search(design, { frozen, only, fastest: true }) }));
  return { ...none, stuck: each.filter((x) => !x.r.plan && x.r.complete).map((x) => x.only), complete: each.every((x) => x.r.complete) };
}
