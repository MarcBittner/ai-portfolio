/** Invented pay contracts and the ranges drawn from them. Nothing here ever returns one man's figure. */
import { POSITIONS } from "./domain";
import { PAY_BASE, TIERS } from "./priv";
import { mulberry32 } from "./rng";
import type { SportKey } from "./ui";

export const MIN_GROUP = 8;
export const AS_OF = "2026-12-27";
const BEFORE = "2026-11-27";
export const LEVELS = ["Biggest budgets", "Middle budgets", "Smaller budgets"] as const;
export const YEARS = ["Freshman", "Sophomore", "Junior", "Senior", "Graduate"] as const;
export const METHODS = {
  "1.2": { name: "Method 1.2, December 2026", from: "2025-07-01", semester: false,
    counts: "A signed agreement for a full year of pay between a program and a player.",
    age: "Signed from July 1, 2025 to December 27, 2026.",
    out: "Left out: one-semester deals, signing and performance bonuses, verbal offers, and deals with sponsors." },
  "1.1": { name: "Method 1.1, September 2026", from: "2025-01-01", semester: true,
    counts: "A signed agreement for a year of pay, or for one semester counted twice.",
    age: "Signed from January 1, 2025 to December 27, 2026.",
    out: "Left out: signing and performance bonuses, verbal offers, and deals with sponsors." },
} as const;
export type MethodKey = keyof typeof METHODS;
export const methodOf = (v: unknown): MethodKey => (v === "1.1" ? "1.1" : "1.2");

export interface Contract { pos: string; tier: number; level: number; year: number; date: string; amount: number; semester: boolean }
export interface Range { n: number; low: number; mid: number; high: number; from: string; to: string }

const TIER_PAY = [1.9, 1, 0.42, 0.14];
const made = new Map<SportKey, Contract[]>();

export function contracts(sport: SportKey): Contract[] {
  const have = made.get(sport);
  if (have) return have;
  const r = mulberry32(sport === "football" ? 1227 : 3109);
  const pick = (w: number[]) => { let x = r() * w.reduce((a, b) => a + b, 0); for (let i = 0; i < w.length; i++) { x -= w[i]; if (x < 0) return i; } return w.length - 1; };
  const spots = POSITIONS[sport === "football" ? "Football" : "Basketball"];
  // Month 0 is January 2025. Signing gathers in December and January.
  const months: number[] = Array.from({ length: 24 }, (_, i) => (i % 12 === 11 ? 6 : i % 12 === 0 ? 3.5 : i % 12 === 3 ? 2 : 1));
  months[23] = 7;
  const out: Contract[] = [];
  for (let k = 0; k < 1280; k++) {
    const pos = spots[pick(spots.map((s) => s.target))].pos;
    const tier = pick(pos === "C" ? [3, 25, 40, 32] : [10, 26, 36, 28]);
    const level = pick([30, 42, 28]);
    const year = pick([20, 24, 26, 22, 8]);
    const m = pick(months);
    const date = `${m < 12 ? 2025 : 2026}-${String((m % 12) + 1).padStart(2, "0")}-${String(1 + Math.floor(r() * 27)).padStart(2, "0")}`;
    const spread = Math.exp((r() + r() + r() - 1.5) * 0.45);
    const amount = Math.max(5, Math.round((PAY_BASE[pos] ?? 150) * TIER_PAY[tier] * [1.34, 1, 0.7][level] * (0.9 + year * 0.05) * (0.9 + m * 0.0065) * spread));
    out.push({ pos, tier, level, year, date, amount, semester: r() < 0.09 });
  }
  made.set(sport, out);
  return out;
}

export function counted(sport: SportKey, method: MethodKey, until = AS_OF): Contract[] {
  const m = METHODS[method];
  return contracts(sport).filter((c) => c.date >= m.from && c.date <= until && (m.semester || !c.semester));
}

/** Low and high are the quarter and three-quarter marks, so no single contract sets an end. */
function rangeOf(list: Contract[]): Range | null {
  if (list.length < MIN_GROUP) return null;
  const a = list.map((c) => c.amount).sort((x, y) => x - y), d = list.map((c) => c.date).sort();
  const q = (p: number) => { const i = (a.length - 1) * p, lo = Math.floor(i); return Math.round((a[lo] + (a[Math.ceil(i)] - a[lo]) * (i - lo)) / 5) * 5; };
  return { n: a.length, low: q(0.25), mid: q(0.5), high: q(0.75), from: d[0], to: d[d.length - 1] };
}

export interface Group { n: number; range: Range | null }
export function group(sport: SportKey, method: MethodKey, pos: string, tier: number, until = AS_OF): Group {
  const list = counted(sport, method, until).filter((c) => c.pos === pos && c.tier === tier);
  return { n: list.length, range: rangeOf(list) };
}

export interface CutRow { label: string; n: number; range: Range | null; why: string | null }
/** One cut at a time. If what stays hidden adds up to fewer than 8, one more is hidden, so nothing can be had by subtraction. */
export function cut(sport: SportKey, method: MethodKey, pos: string, tier: number, by: "level" | "year"): CutRow[] {
  const list = counted(sport, method).filter((c) => c.pos === pos && c.tier === tier);
  const parts = (by === "level" ? LEVELS : YEARS).map((label, i) => ({ label, list: list.filter((c) => c[by] === i) }));
  const hidden = new Set(parts.filter((p) => p.list.length < MIN_GROUP).map((p) => p.label));
  const rest = () => parts.filter((p) => hidden.has(p.label)).reduce((s, p) => s + p.list.length, 0);
  while (rest() > 0 && rest() < MIN_GROUP && hidden.size < parts.length) {
    const next = parts.filter((p) => !hidden.has(p.label)).sort((a, b) => a.list.length - b.list.length)[0];
    hidden.add(next.label);
  }
  return parts.map((p) => {
    const few = p.list.length < MIN_GROUP;
    const why = !hidden.has(p.label) ? null : few ? `Not enough players to show a range: ${p.list.length} of the ${MIN_GROUP} needed.`
      : "Not shown. Beside the other rows it would give the small group away.";
    return { label: p.label, n: p.list.length, range: hidden.has(p.label) ? null : rangeOf(p.list), why };
  });
}

export interface Move { now: Range | null; then: Range | null; added: number; why: string | null }
export function movement(sport: SportKey, method: MethodKey, pos: string, tier: number): Move {
  const now = group(sport, method, pos, tier), then = group(sport, method, pos, tier, BEFORE), added = now.n - then.n;
  const why = !now.range || !then.range ? "Not enough players to show a range."
    : added < MIN_GROUP ? (added === 0 ? "No new contracts in 30 days." : `Only ${added} new in 30 days. ${MIN_GROUP} are needed, or the change would point at them.`) : null;
  return { now: why ? null : now.range, then: why ? null : then.range, added, why };
}

export const tierIndex = (t: string) => Math.max(0, TIERS.indexOf(t as (typeof TIERS)[number]));
