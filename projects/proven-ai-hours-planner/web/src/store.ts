import { parseClaims, parseLog, crossCheck } from "./parse";
import { analyse, totals, whole } from "./rules";
import { sampleClaims, sampleLog } from "./sample";
import type { Claim, Finding, Plan, PlanSettings, Row, Standard } from "./types";

const KEY = "proven-hours";

export interface Money { rate: number; seats: number; seatPrice: number }
export interface Own { claims: string; log: string }
export interface State {
  claims: Claim[]; rows: Row[]; own: Own | null; standard: Standard; plan: PlanSettings; approved: string[]; money: Money;
}

export const DEFAULTS = {
  standard: { share: 25, weeks: 3 } as Standard,
  plan: { hours: 16, keepComparison: true, comeBack: 40, sessionHours: 4, clinicHours: 3, overrides: {} } as PlanSettings,
  money: { rate: 58, seats: 260, seatPrice: 28 } as Money,
};

/** Lowest and highest value of every number field, for the fields and for what a reload brings back. */
export const LIMITS = {
  share: [1, 100], weeks: [1, 4], hours: [0, 200], comeBack: [0, 100], sessionHours: [1, 40], clinicHours: [1, 40],
  rate: [1, 1000], seats: [0, 1_000_000], seatPrice: [0, 10_000],
} as const;

export const start = (): State => ({ claims: sampleClaims(), rows: sampleLog(), own: null, approved: [], ...structuredClone(DEFAULTS) });

export function readOwn(own: Own): { claims: Claim[]; rows: Row[]; claimErrors: string[]; logErrors: string[] } {
  const c = parseClaims(own.claims);
  const l = parseLog(own.log);
  const logErrors = c.errors.length || l.errors.length ? l.errors : crossCheck(c.rows, l.rows);
  return { claims: c.rows, rows: l.rows, claimErrors: c.errors, logErrors };
}

export function save(box: Pick<Storage, "setItem">, s: State): boolean {
  const { own, standard, plan, approved, money } = s;
  try {
    box.setItem(KEY, JSON.stringify({ own, standard, plan, approved, money }));
    return true;
  } catch {
    return false;
  }
}

type Loose = Record<string, unknown>;
const object = (x: unknown): Loose => (x && typeof x === "object" && !Array.isArray(x) ? (x as Loose) : {});

function numbers<T extends object>(defaults: T, stored: unknown): T {
  const out = { ...defaults } as Loose;
  for (const [k, v] of Object.entries(object(stored))) {
    const limit = LIMITS[k as keyof typeof LIMITS];
    if (limit && k in out && Number.isInteger(v) && (v as number) >= limit[0] && (v as number) <= limit[1]) out[k] = v;
  }
  return out as T;
}

export function load(box: Pick<Storage, "getItem">): State {
  const s = start();
  let raw: Loose;
  try {
    raw = object(JSON.parse(box.getItem(KEY) ?? "{}"));
  } catch {
    return s;
  }
  const own = object(raw.own);
  if (typeof own.claims === "string" && typeof own.log === "string") {
    const text = { claims: own.claims, log: own.log };
    const r = readOwn(text);
    if (!r.claimErrors.length && !r.logErrors.length) Object.assign(s, { claims: r.claims, rows: r.rows, own: text });
  }
  s.standard = numbers(s.standard, raw.standard);
  s.money = numbers(s.money, raw.money);
  const plan = object(raw.plan);
  s.plan = numbers(s.plan, plan);
  if (typeof plan.keepComparison === "boolean") s.plan.keepComparison = plan.keepComparison;
  for (const [k, v] of Object.entries(object(plan.overrides))) if (v === "must" || v === "skip") s.plan.overrides[k] = v;
  if (Array.isArray(raw.approved)) s.approved = raw.approved.filter((x): x is string => typeof x === "string");
  return s;
}

export function findingsOf(s: Pick<State, "claims" | "rows" | "standard">, approved: string[] = []): Finding[] {
  return analyse(s.claims, s.rows, s.standard)
    .map((f) => (f.connector === "open" && approved.includes(f.task) ? { ...f, connector: "approved" as const } : f));
}

export function factsFor(findings: Finding[], plan: Plan, money: Money) {
  const t = totals(findings);
  const blocked = new Set(plan.left.filter((l) => l.action.blocked).map((l) => l.action.task));
  return {
    claimed: t.claimed, holds: t.holds, low: t.low, high: t.high,
    tasks: findings.map((f) => ({
      task: f.task, team: f.team, verdict: f.verdict, reason: f.reason, claimed: whole(f.claimed),
      holds: f.holds, low: f.low, high: f.high,
    })),
    plan: plan.picked.map((p) => ({ task: p.action.task, action: p.action.kind, people: p.people, cost: p.cost, gain: p.gain })),
    plan_hours: plan.used, plan_gain: plan.gain, waiting: [...blocked].map((task) => ({ task })),
    rate: money.rate, seats: money.seats, seat_price: money.seatPrice,
  };
}
