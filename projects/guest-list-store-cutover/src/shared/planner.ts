import { FIXES, fixesIn } from "./fixes.ts";
import type { Fix } from "./fixes.ts";
import { addDays, blockers, brokenBy, horizon, moveDays } from "./rules.ts";
import type { Engineer, Evidence, FixId, Settings, WeddingEvidence } from "./types.ts";

export interface Step {
  fix: FixId;
  owner: string;
  partner: string | null;
  start: number;
  finish: number;
  /** Day the fix goes live, which is later than `finish` when it has to wait for another fix. Null: never this week. */
  liveOn: number | null;
}

export interface Plan {
  steps: Step[];
  /** Wedding id to the day it moves. */
  moves: Record<string, number>;
  score: Score;
}

interface Score { weddings: number; guests: number; days: number; wait: number }

const better = (a: Score, b: Score): boolean =>
  a.weddings !== b.weddings ? a.weddings > b.weddings
  : a.guests !== b.guests ? a.guests > b.guests
  : a.days !== b.days ? a.days < b.days
  : a.wait < b.wait;

/** A fix finished during a day is live the next working morning. */
const liveMorning = (days: number[], finish: number): number => days[Math.ceil(finish - 1e-9)] ?? Infinity;

interface Timeline { moves: Record<string, number>; live: Partial<Record<FixId, number>>; weddings: number; guests: number; wait: number }

function runWeek(evidence: Evidence, settings: Settings, ready: Map<FixId, number>): Timeline {
  let waiting: WeddingEvidence[] = evidence.weddings.filter((w) => w.store === "firebase");
  let live = evidence.shipped;
  const out: Timeline = { moves: {}, live: {}, weddings: 0, guests: 0, wait: 0 };
  for (const day of moveDays(evidence.asOf)) {
    let next = evidence.shipped;
    for (const fix of FIXES) if ((ready.get(fix.id) ?? Infinity) <= day) next |= fix.bit;
    // A finished fix stays back while it would make a matching wedding wrong.
    if (next !== live && brokenBy(waiting, live, next).length === 0) {
      for (const fix of fixesIn(next & ~live)) out.live[fix.id] = day;
      live = next;
    }
    const today = addDays(evidence.asOf, day);
    waiting = waiting.filter((w) => {
      if (blockers(w, today, live, settings).length) return true;
      out.moves[w.id] = day;
      out.weddings += 1;
      out.guests += w.headcount;
      out.wait += day;
      return false;
    });
  }
  return out;
}

export interface Limits {
  without?: FixId;
  /** Engineers who first finish what they are on now. */
  stay?: boolean;
}

/** Tries every order of the open fixes and every owner who knows the area or is on the fix already, and keeps the best week. */
export function bestPlan(evidence: Evidence, team: Engineer[], settings: Settings, limits: Limits = {}): Plan {
  const open = FIXES.filter((f) => !(evidence.shipped & f.bit) && f.id !== limits.without);
  const workDays = moveDays(evidence.asOf);
  const weeks = new Map<string, Timeline>();
  const visited = new Set<string>();
  let best: Plan | null = null;
  let bestWeek: Timeline | null = null;
  const cursor = team.map(() => 0);
  const steps: Step[] = [];

  if (limits.stay) {
    team.forEach((person, i) => {
      const fix = FIXES.find((f) => f.id === person.busyOn);
      if (!fix || evidence.shipped & fix.bit) return;
      const finish = Math.min(settings.fixDays[fix.id], person.freeDays);
      cursor[i] = finish;
      if (finish >= settings.fixDays[fix.id]) {
        steps.push({ fix: fix.id, owner: person.name, partner: null, start: 0, finish, liveOn: null });
      }
    });
  }

  const consider = () => {
    const ready = new Map<FixId, number>();
    for (const s of steps) ready.set(s.fix, Math.min(ready.get(s.fix) ?? Infinity, liveMorning(workDays, s.finish)));
    const key = FIXES.map((f) => ready.get(f.id) ?? "-").join();
    let week = weeks.get(key);
    if (!week) weeks.set(key, (week = runWeek(evidence, settings, ready)));
    const days = steps.reduce((sum, s) => sum + (s.finish - s.start) * (s.partner ? 2 : 1), 0);
    const score = { weddings: week.weddings, guests: week.guests, days, wait: week.wait };
    if (!best || better(score, best.score)) {
      best = { steps: steps.map((s) => ({ ...s })), moves: week.moves, score };
      bestWeek = week;
    }
  };

  const place = (left: Fix[]) => {
    // Two people with the same knowledge and days left are the same person for the plan.
    const people = team.map((p, i) => `${p.knows.join("+")}:${p.busyOn}:${p.freeDays}:${cursor[i]}`).sort().join();
    const state = `${people}|${steps.map((s) => `${s.fix}${s.finish}${s.partner ? "+" : ""}`).sort().join()}`;
    if (visited.has(state)) return;
    visited.add(state);
    consider();
    for (const fix of left) {
      const days = settings.fixDays[fix.id];
      const rest = left.filter((f) => f !== fix);
      const experts = team.filter((p) => p.knows.includes(fix.area)).length;
      const put = (owner: number, partner: number | null) => {
        const start = Math.max(cursor[owner]!, partner === null ? 0 : cursor[partner]!);
        const finish = start + days;
        if (finish > team[owner]!.freeDays || (partner !== null && finish > team[partner]!.freeDays)) return;
        const before = [...cursor];
        cursor[owner] = finish;
        if (partner !== null) cursor[partner] = finish;
        steps.push({ fix: fix.id, owner: team[owner]!.name, partner: partner === null ? null : team[partner]!.name, start, finish, liveOn: null });
        place(rest);
        steps.pop();
        before.forEach((v, i) => { cursor[i] = v; });
      };
      team.forEach((person, i) => {
        if (!person.knows.includes(fix.area) && person.busyOn !== fix.id) return;
        if (settings.pair && experts === 1) team.forEach((_, j) => { if (j !== i) put(i, j); });
        else put(i, null);
      });
    }
  };
  place(open.filter((f) => !steps.some((s) => s.fix === f.id)));

  const plan = best! as Plan;
  for (const step of plan.steps) step.liveOn = bestWeek!.live[step.fix] ?? null;
  plan.steps.sort((a, b) => a.finish - b.finish || a.start - b.start);
  return plan;
}

export type Verdict = "do" | "stop" | "skip" | "short" | "live";

export interface FixAdvice {
  fix: Fix;
  verdict: Verdict;
  step: Step | null;
  /** Weddings that move this week because of the fix, or would if somebody were free for it. */
  weddings: number;
  reason: string;
}

export interface Advice {
  plan: Plan;
  today: string[];
  later: string[];
  fixes: FixAdvice[];
  /** Weddings lost this week if everybody first finishes what they are on. */
  stayCost: number;
  soleExperts: { area: string; name: string }[];
}

const some = (n: number, one: string): string => `${n} ${n === 1 ? one : `${one}s`}`;

/** Why a fix worth doing is not in the plan: too few days, no second person, or a better use of the same days. */
function whyShort(fix: Fix, team: Engineer[], settings: Settings): string {
  const need = settings.fixDays[fix.id];
  const experts = team.filter((p) => p.knows.includes(fix.area));
  const pair = settings.pair && experts.length === 1;
  const work = `it needs ${some(need, "day")} of ${fix.area} work${pair ? " from two people" : ""}`;
  if (!experts.length) return `${work} and nobody on the team knows it.`;
  const free = `${experts.map((p) => `${p.name} has ${p.freeDays}`).join(", ")} free`;
  if (experts.every((p) => p.freeDays < need)) return `${work}. ${free}.`;
  if (pair && !team.some((p) => p !== experts[0] && p.freeDays >= need)) return `${work}. ${free}, and nobody else has that many.`;
  return `${work}. ${free}, and the plan spends it on fixes that are worth more.`;
}

export function advise(evidence: Evidence, team: Engineer[], settings: Settings): Advice {
  const plan = bestPlan(evidence, team, settings);
  const fixes = FIXES.map((fix): FixAdvice => {
    if (evidence.shipped & fix.bit) return { fix, verdict: "live", step: null, weddings: 0, reason: "Live in the worker." };
    const step = plan.steps.find((s) => s.fix === fix.id) ?? null;
    if (step) {
      const without = bestPlan(evidence, team, settings, { without: fix.id }).score;
      const weddings = plan.score.weddings - without.weddings, guests = plan.score.guests - without.guests;
      return { fix, verdict: "do", step, weddings, reason: weddings > 0
        ? `Without it, ${weddings} fewer ${weddings === 1 ? "wedding moves" : "weddings move"} by ${horizon(evidence.asOf)}.`
        : guests > 0 ? `Without it, as many weddings move by ${horizon(evidence.asOf)}, but with ${some(guests, "fewer guest")}.`
        : "Without it, as many weddings move, but later or with more days of work." };
    }
    const helper: Engineer = { name: "one more person", freeDays: 5, knows: [fix.area], busyOn: null };
    const weddings = bestPlan(evidence, [...team, helper], { ...settings, pair: false }).score.weddings
      - bestPlan(evidence, [...team, helper], { ...settings, pair: false }, { without: fix.id }).score.weddings;
    if (weddings > 0) {
      return { fix, verdict: "short", step, weddings, reason: `Worth ${some(weddings, "wedding")}, but ${whyShort(fix, team, settings)}` };
    }
    const busy = team.filter((p) => p.busyOn === fix.id).map((p) => p.name);
    return { fix, verdict: busy.length ? "stop" : "skip", step, weddings: 0,
      reason: `No wedding moves sooner because of it${busy.length ? `. ${busy.join(" and ")} can stop` : ""}.` };
  });
  const entries = Object.entries(plan.moves);
  return {
    plan, fixes,
    today: entries.filter(([, day]) => day === 0).map(([id]) => id),
    later: entries.filter(([, day]) => day > 0).map(([id]) => id),
    // Pairing binds the plan but not work that is already running, so staying can win there. It then costs nothing.
    stayCost: team.some((p) => p.busyOn) ? Math.max(0, plan.score.weddings - bestPlan(evidence, team, settings, { stay: true }).score.weddings) : 0,
    soleExperts: [...new Set(FIXES.map((f) => f.area))].flatMap((area) => {
      const experts = team.filter((p) => p.knows.includes(area));
      return experts.length === 1 ? [{ area, name: experts[0]!.name }] : [];
    }),
  };
}
