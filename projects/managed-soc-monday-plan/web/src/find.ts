import { count, Week } from "./plan.ts";
import type { Problem, Result, Step } from "./plan.ts";
import { NO_CHANGE } from "./types.ts";
import type { Plan } from "./types.ts";

export const MOVES = [-60, 60];
export const WINDOWS = [60, 240];

/** Every plan with at most one change of each kind, cheapest first; equal cost puts fewer changes first. */
export function allPlans(week: Week): Plan[] {
  const { shifts, clients } = week.book;
  const staffed = shifts.map((s, i) => ({ s, i })).filter(({ s }) => s.heads > 0);
  const moves: Plan["move"][] = [null, ...staffed.flatMap(({ i }) => MOVES.map((minutes) => ({ shift: i, minutes })))];
  const groups: Plan["group"][] = [null, ...week.noisy.flatMap(({ client, rule }) => WINDOWS.map((window) => ({ client, rule, window })))];
  const nights: Plan["night"][] = week.night ? ["none", "on-call", "staffed"] : ["none"];
  const hires = [null, ...staffed.map(({ i }) => i)];
  const planned = clients.filter((c) => c.planned).map((c) => c.name);
  const holds = [[], ...planned.map((p) => [p]), ...(planned.length > 1 ? [planned] : [])];
  const plans: Plan[] = [];
  for (const move of moves) for (const group of groups) for (const night of nights) for (const hire of hires) for (const hold of holds) {
    if (group && hold.includes(group.client)) continue;
    plans.push({ move, group, night, hire, hold });
  }
  const size = (p: Plan) => Number(!!p.move) + Number(!!p.group) + Number(p.night !== "none") + Number(p.hire !== null) + p.hold.length;
  return plans
    .map((plan) => ({ plan, cost: week.cost(plan), size: size(plan) }))
    .sort((a, b) => a.cost - b.cost || a.size - b.size)
    .map((x) => x.plan);
}

export interface Search {
  best: Result;
  /** Plans replayed, and plans left out unplayed because they hide an incident or cannot be ready. */
  tried: number;
  hiding: number;
  notReady: number;
  /** The cheaper plan that came closest, when one passed. */
  runnerUp: Result | null;
  /** When nothing passes: the cheapest plan that would pass if hires and notice took no time. */
  later: { result: Result; weeks: number } | null;
}

const closer = (a: Result, b: Result | null) => {
  if (!b) return true;
  const below = (r: Result) => r.clients.filter((c) => c.below).length;
  return (below(a) - below(b) || a.criticalLate - b.criticalLate || a.late - b.late || a.cost - b.cost) < 0;
};

/** Replays plans from the cheapest up; among plans of the lowest passing cost it takes the one with fewest late. `pause` lets the page draw in between. */
export async function findPlan(week: Week, pause: (tried: number) => Promise<boolean>): Promise<Search | null> {
  const hides = new Map<string, boolean>();
  const hidesIncident = (p: Plan) => {
    const key = JSON.stringify(p.group);
    if (!hides.has(key)) hides.set(key, week.hides(p).length > 0);
    return hides.get(key)!;
  };
  let tried = 0;
  let hiding = 0;
  let notReady = 0;
  let nearest: Result | null = null;
  // The nearest miss among plans of a lower cost than the one now being replayed.
  let cheaper: Result | null = null;
  let level = 0;
  const waiting: Plan[] = [];
  let mark = Date.now();
  const rest = async () => {
    if (Date.now() - mark < 40) return true;
    const go = await pause(tried);
    mark = Date.now();
    return go;
  };
  let best: Result | null = null;
  for (const plan of allPlans(week)) {
    if (best && week.cost(plan) > best.cost + 0.5) break;
    if (hidesIncident(plan)) {
      hiding++;
      continue;
    }
    if (week.late(plan).length) {
      notReady++;
      waiting.push(plan);
      continue;
    }
    if (!(await rest())) return null;
    tried++;
    const result = week.evaluate(plan);
    if (result.cost > level + 0.5) {
      cheaper = nearest;
      level = result.cost;
    }
    if (result.passes) {
      if (closer(result, best)) best = result;
    } else if (!best && closer(result, nearest)) nearest = result;
  }
  if (best) return { best, tried, hiding, notReady, runnerUp: cheaper, later: null };
  let later: Search["later"] = null;
  for (const plan of waiting) {
    if (!(await rest())) return null;
    tried++;
    const result = week.evaluate(plan);
    if (result.problems.every((p) => p.kind === "lead")) {
      later = { result, weeks: Math.max(...week.steps(plan).map((s) => s.lead)) };
      break;
    }
  }
  return { best: nearest ?? week.evaluate(), tried, hiding, notReady, runnerUp: null, later };
}

export interface StepProof {
  step: Step;
  /** What goes wrong when only this step is left out. */
  loses: string;
}

const summary = (r: Result) => {
  const below = r.clients.filter((c) => c.below).map((c) => c.client.name);
  const parts: string[] = [];
  if (below.length) parts.push(`${below.length > 3 ? `${below.slice(0, 2).join(", ")} and ${below.length - 2} more` : list(below)} ${below.length > 1 ? "fall" : "falls"} below contract`);
  if (r.criticalLate) parts.push(`${count(r.criticalLate, "Critical alert")} picked up late`);
  const other = r.problems.filter((p) => p.kind !== "client" && p.kind !== "critical").map((p) => p.text);
  return [...parts, ...other].join("; ");
};

export const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);

export function proveSteps(week: Week, plan: Plan): StepProof[] {
  return week.steps(plan).map((step) => {
    const without = week.evaluate(step.without);
    return { step, loses: without.passes ? "Nothing breaks. The other steps are enough." : `Without it: ${summary(without)}.` };
  });
}

export { summary };

/** The reflex answer: one more analyst on whichever shift helps most, notice period ignored. */
export function bestHire(week: Week): Result | null {
  let best: Result | null = null;
  week.book.shifts.forEach((s, hire) => {
    if (!s.heads) return;
    const result = week.evaluate({ ...NO_CHANGE, hire });
    if (closer(result, best)) best = result;
  });
  return best;
}

export interface Stress {
  runs: number;
  holds: number;
  /** Runs in which each client fell below contract, and runs lost to late Critical alerts, a hidden incident or the margin. */
  clients: [string, number][];
  critical: number;
  hidden: number;
  margin: number;
}

export const STRESS = { runs: 20, minutes: 15, handling: 0.25 };

/** The same week, twenty times, each a little different: alerts move by minutes and handling times stretch or shrink. */
export async function stress(week: Week, plan: Plan, pause: () => Promise<boolean>): Promise<Stress | null> {
  let seed = 1;
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const swing = (most: number) => (random() * 2 - 1) * most;
  const falls = new Map<string, number>();
  const out: Stress = { runs: STRESS.runs, holds: 0, clients: [], critical: 0, hidden: 0, margin: 0 };
  for (let run = 0; run < STRESS.runs; run++) {
    if (!(await pause())) return null;
    const alerts = week.book.alerts.map((a) => ({
      ...a,
      wall: Math.min(10_079, Math.max(0, Math.round(a.wall + swing(STRESS.minutes)))),
      minutes: a.minutes * (1 + swing(STRESS.handling)),
    }));
    const result = new Week({ ...week.book, alerts }, week.settings, week.monday).evaluate(plan);
    const has = (kind: Problem["kind"]) => result.problems.some((p) => p.kind === kind);
    // Notice is about the calendar, not about the week that is varied here.
    if (result.problems.every((p) => p.kind === "lead")) out.holds++;
    for (const c of result.clients) if (c.below) falls.set(c.client.name, (falls.get(c.client.name) ?? 0) + 1);
    if (has("critical")) out.critical++;
    if (has("hidden")) out.hidden++;
    if (has("margin")) out.margin++;
  }
  out.clients = [...falls].sort((a, b) => b[1] - a[1]);
  return out;
}
