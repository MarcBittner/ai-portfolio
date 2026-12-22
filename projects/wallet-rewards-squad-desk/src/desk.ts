import { BASELINE, ENGINEERS, EXPERIMENTS, FOCUS, ITEMS, QUARTER_WEEKS, SQUADS, TARGET } from "./data.js";
import type { Arm, Engineer, Experiment, Item, Kpi, SquadId } from "./data.js";

export interface Choices {
  extraWeeks: Record<string, number>;
  moves: Record<string, SquadId>;
  pinned: string[];
  exploration: number;
}

export const START: Choices = { extraWeeks: {}, moves: {}, pinned: [], exploration: 10 };
export const SQUAD_MIN = 2;
export const SQUAD_MAX = 4;

export class Refused extends Error {}

export type Call = "Ship" | "Stop" | "Keep running" | "Drop";
export interface Result {
  id: string; name: string; kpi: Kpi; hypothesis: string; users: number; needed: number;
  control: number; variant: number; lift: number; p: number; farmControl: number; farmVariant: number;
  costPerExtra: number | null; call: Call; why: string; learned: string | null; weeklyPerArm: number;
}

// Two-sided p-value from the normal distribution (Zelen & Severo approximation).
function pValue(z: number): number {
  const x = Math.abs(z);
  const t = 1 / (1 + 0.2316419 * x);
  const tail = (Math.exp((-x * x) / 2) / Math.sqrt(2 * Math.PI)) *
    t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return Math.min(1, 2 * tail);
}

function difference(a: number, na: number, b: number, nb: number): number {
  const pool = (a + b) / (na + nb);
  const se = Math.sqrt(pool * (1 - pool) * (1 / na + 1 / nb));
  return se === 0 ? 1 : pValue((b / nb - a / na) / se);
}

// Users per arm for 80% power at a two-sided 5% level.
export function sampleSize(base: number, lift: number): number {
  const p2 = base + lift;
  return Math.ceil(((1.96 + 0.8416) ** 2 * (base * (1 - base) + p2 * (1 - p2))) / lift ** 2);
}

function grown(arm: Arm, weeks: number, perWeek: number): Arm {
  const users = arm.users + weeks * perWeek;
  const k = users / arm.users;
  return { users, converted: Math.round(arm.converted * k), farmed: Math.round(arm.farmed * k) };
}

export function judge(e: Experiment, weeks = 0): Result {
  const c = grown(e.control, weeks, e.weeklyPerArm);
  const v = grown(e.variant, weeks, e.weeklyPerArm);
  const rc = c.converted / c.users;
  const rv = v.converted / v.users;
  const needed = sampleSize(rc, e.minLift / 100);
  const p = difference(c.converted, c.users, v.converted, v.users);
  const fc = c.farmed / c.users;
  const fv = v.farmed / v.users;
  const farming = fv > fc * 1.5 && difference(c.farmed, c.users, v.farmed, v.users) < 0.05;
  const lift = (rv - rc) * 100;
  let call: Call;
  let why: string;
  if (farming) {
    call = "Stop";
    why = `Suspected farming rose from ${(fc * 100).toFixed(1)}% to ${(fv * 100).toFixed(1)}% of wallets.`;
  } else if (c.users < needed) {
    call = "Keep running";
    why = `${c.users.toLocaleString("en-US")} of ${needed.toLocaleString("en-US")} wallets per arm. Too early to call.`;
  } else if (p < 0.05 && lift >= e.minLift * 0.75) {
    call = "Ship";
    why = `Enough traffic, and the ${lift.toFixed(1)} point lift is unlikely to be chance.`;
  } else {
    call = "Drop";
    why = `Enough traffic to see a ${e.minLift} point lift, and there is none worth keeping.`;
  }
  const extra = v.converted - rc * v.users;
  return {
    id: e.id, name: e.name, kpi: e.kpi, hypothesis: e.hypothesis, users: c.users, needed,
    control: rc * 100, variant: rv * 100, lift, p, farmControl: fc * 100, farmVariant: fv * 100,
    costPerExtra: extra > 0 && p < 0.05 ? (v.converted * e.rewardUsd) / extra : null,
    call, why, learned: call === "Keep running" ? null : e.learned, weeklyPerArm: e.weeklyPerArm,
  };
}

export type Status = "Committed" | "Does not fit" | "Stopped by experiment";
export interface Planned extends Item { sure: number; score: number; status: Status; pinned: boolean; note: string }
export interface Squad { id: SquadId; name: string; engineers: number; capacity: number; used: number; exploration: number }
export interface Person extends Engineer { onPlan: boolean; next: string }
export interface Forecast { kpi: Kpi; now: number; expected: number; target: number }
export interface Desk {
  results: Result[]; items: Planned[]; squads: Squad[]; people: Person[]; forecast: Forecast[]; update: string[]; choices: Choices;
}

const round = (n: number) => Math.round(n * 10) / 10;

export function parse(body: unknown): Choices {
  const b = (body ?? {}) as Partial<Choices>;
  const record = <T>(value: unknown, ids: string[], ok: (v: unknown) => v is T): Record<string, T> =>
    Object.fromEntries(Object.entries((value ?? {}) as object).filter(([k, v]) => ids.includes(k) && ok(v))) as Record<string, T>;
  return {
    extraWeeks: record(b.extraWeeks, EXPERIMENTS.map((e) => e.id),
      (v): v is number => Number.isInteger(v) && (v as number) >= 0 && (v as number) <= 26),
    moves: record(b.moves, ENGINEERS.map((e) => e.id), (v): v is SquadId => v === "activation" || v === "retention"),
    pinned: Array.isArray(b.pinned) ? ITEMS.map((i) => i.id).filter((id) => b.pinned!.includes(id)) : [],
    exploration: typeof b.exploration === "number" && b.exploration >= 0 && b.exploration <= 30 ? b.exploration : 10,
  };
}

export function desk(choices: Choices): Desk {
  const engineers = ENGINEERS.map((e) => ({ ...e, squad: choices.moves[e.id] ?? e.squad }));
  const results = EXPERIMENTS.map((e) => judge(e, choices.extraWeeks[e.id] ?? 0));

  const ids = Object.keys(SQUADS) as SquadId[];
  for (const id of ids) {
    const n = engineers.filter((e) => e.squad === id).length;
    if (n < SQUAD_MIN || n > SQUAD_MAX) {
      throw new Refused(`${SQUADS[id]} would have ${n} engineers. Keep each squad at ${SQUAD_MIN} to ${SQUAD_MAX}.`);
    }
  }

  const scored: Planned[] = ITEMS.map((item) => {
    const call = results.find((r) => r.id === item.experiment)?.call;
    const sure = call === "Ship" ? 0.95 : call === "Keep running" ? 0.4 : call ? 0 : item.confidence;
    return {
      ...item, sure, score: round((item.lift * sure * 10) / item.weeks), pinned: choices.pinned.includes(item.id),
      status: sure === 0 ? "Stopped by experiment" : "Does not fit",
      note: call === "Ship" ? "Proven by its experiment" : call === "Keep running" ? "Still being tested" :
        call ? `Experiment says ${call.toLowerCase()}` : "Not tested yet",
    };
  });
  scored.sort((a, b) => Number(b.pinned) - Number(a.pinned) || b.score - a.score || a.weeks - b.weeks);

  const squads: Squad[] = ids.map((id) => {
    const mine = engineers.filter((e) => e.squad === id);
    const total = mine.reduce((sum, e) => sum + (QUARTER_WEEKS - e.weeksOut) * FOCUS, 0);
    const exploration = (total * choices.exploration) / 100;
    let left = total - exploration;
    for (const item of scored.filter((i) => i.squad === id && i.status === "Does not fit")) {
      if (item.weeks <= left) {
        item.status = "Committed";
        left -= item.weeks;
      } else {
        item.note = `${item.note}. Needs ${item.weeks} weeks, ${round(left)} left`;
      }
    }
    return {
      id, name: SQUADS[id], engineers: mine.length, capacity: round(total - exploration),
      used: round(total - exploration - left), exploration: round(exploration),
    };
  });

  const people: Person[] = engineers.map((e) => {
    const match = scored.find((i) => i.squad === e.squad && i.status === "Committed" && i.skill === e.growthGoal);
    return {
      ...e, onPlan: Boolean(match),
      next: match ? `Lead a piece of "${match.title}"` :
        choices.exploration > 0 ? `Nothing on the plan uses ${e.growthGoal}. Give them exploration time on it` :
          `Nothing on the plan uses ${e.growthGoal}, and exploration time is zero`,
    };
  });

  const forecast: Forecast[] = (["activation", "retention"] as Kpi[]).map((kpi) => ({
    kpi, now: BASELINE[kpi], target: TARGET[kpi],
    expected: round(scored.filter((i) => i.kpi === kpi && i.status === "Committed")
      .reduce((sum, i) => sum + i.lift * i.sure, BASELINE[kpi])),
  }));

  const titles = (status: Status) => scored.filter((i) => i.status === status).map((i) => i.title).join("; ") || "nothing";
  const update = [
    ...forecast.map((f) => `${f.kpi === "activation" ? "Activation" : "Week-4 retention"}: ${f.now}% now, ${f.expected}% expected, ${f.target}% target.`),
    `Committed this quarter: ${titles("Committed")}.`,
    `Does not fit: ${titles("Does not fit")}.`,
    `Stopped by an experiment: ${titles("Stopped by experiment")}.`,
    `Still testing: ${results.filter((r) => r.call === "Keep running").map((r) => r.name).join("; ") || "nothing"}.`,
  ];

  return { results, items: scored, squads, people, forecast, update, choices };
}

export interface Question { text: string; source: string; checked: string }
