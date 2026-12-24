import type { Decision, Desk, Pilot, Reading, Review, Row } from "./types";

export const DECISIONS: [Decision, string, string][] = [
  ["scale", "Scale now", "In this quarter's plan"],
  ["queue", "Next in line", "They pay, but the quarter has no room"],
  ["fix", "Fix first", "Something other than the result is in the way"],
  ["test", "Test first", "The result does not prove a gain yet"],
  ["stop", "Stop", "No sign that they pay, or nobody will know in time"],
];
export const decisionName = (d: Decision) => DECISIONS.find((x) => x[0] === d)![1];

/** Same rounding as the server's sentences, so a figure never appears in two versions. */
export function usd(x: number): string {
  const sign = x < -0.5 ? "-" : "";
  const a = Math.abs(x);
  if (a >= 999_500) return `${sign}$${(a / 1e6).toFixed(1)}M`;
  if (a >= 9_950) return `${sign}$${Math.round(a / 1000)}K`;
  return `${sign}$${Math.round(a).toLocaleString("en-US")}`;
}
export const exact = (x: number) => `${x < -0.5 ? "-" : ""}$${Math.abs(Math.round(x)).toLocaleString("en-US")}`;
export const pct = (x: number) => `${(x * 100).toFixed(Math.abs(x) < 0.01 && x !== 0 ? 3 : 1)}%`;

export function counts(row: Row): number {
  return row.decision === "scale" || row.decision === "queue" ? row.counted : 0;
}

/** What a change did to the plan, for the strip above the table. */
export function changes(before: Review, after: Review, names: Record<string, string>): string[] {
  const old = new Map(before.pilots.map((p) => [p.id, p.decision]));
  const now = new Set(after.pilots.map((p) => p.id));
  const out = after.pilots.flatMap((p) => {
    const was = old.get(p.id);
    if (!was) return [`${names[p.id]} is new: ${decisionName(p.decision)}`];
    return was === p.decision ? [] : [`${names[p.id]}: ${decisionName(was)} → ${decisionName(p.decision)}`];
  });
  return [...out, ...before.pilots.filter((p) => !now.has(p.id)).map((p) => `${names[p.id] ?? p.id} was removed`)];
}

export interface Bar { label: string; amount: number; left: number; width: number; kind: "claim" | "step" | "end" }

/** Positions in percent of a shared scale that always contains zero. */
export function waterfall(claim: number, steps: { label: string; amount: number }[]): Bar[] {
  let at = claim;
  const spans = [{ label: "Claimed by the team", amount: claim, from: 0, to: claim, kind: "claim" as Bar["kind"] }];
  for (const s of steps) {
    spans.push({ label: s.label, amount: s.amount, from: at, to: at + s.amount, kind: "step" });
    at += s.amount;
  }
  spans.push({ label: "Counted, first 12 months", amount: at, from: 0, to: at, kind: "end" });
  const lo = Math.min(0, ...spans.flatMap((s) => [s.from, s.to]));
  const hi = Math.max(1, ...spans.flatMap((s) => [s.from, s.to]));
  const scale = 100 / (hi - lo);
  return spans.map(({ label, amount, from, to, kind }) => ({
    label, amount, kind, left: (Math.min(from, to) - lo) * scale, width: Math.abs(to - from) * scale,
  }));
}

export type Form = Record<string, string>;
const s = (v: unknown) => (v === null || v === undefined ? "" : String(v));

export function toForm(p: Pilot): Form {
  return {
    name: p.name, team: p.team, unit_name: p.unit_name, success_name: p.success_name, claim: s(p.claim),
    claim_basis: p.claim_basis, comparison: p.comparison, ai_units: s(p.ai.units), ai_successes: s(p.ai.successes),
    ai_giveaways: s(p.ai.giveaways), control_units: s(p.control?.units), control_successes: s(p.control?.successes),
    control_giveaways: s(p.control?.giveaways), annual_units: s(p.annual_units), value_kind: p.value_kind,
    orders_per_success: s(p.orders_per_success), minutes_per_success: s(p.minutes_per_success || ""),
    hourly_cost: s(p.hourly_cost || ""), budget_cut: s(p.budget_cut), run_cost: s(p.run_cost), setup_cost: s(p.setup_cost),
    build_weeks: s(p.build_weeks), safety_name: s(p.safety?.name), safety_checked: s(p.safety?.checked),
    safety_bad: s(p.safety?.bad), safety_limit_pct: s(p.safety?.limit_pct), takes_from: s(p.takes_from),
  };
}

export class FormError extends Error {}

const LABEL: Record<string, string> = {
  ai_units: "People with the tool", ai_successes: "Successes with the tool", control_units: "People without the tool",
  control_successes: "Successes without the tool", annual_units: "Volume a year at full use", safety_checked: "Results checked",
  safety_bad: "Results that broke the rule", safety_limit_pct: "Limit",
};

export function num(form: Form, key: string, fallback?: number): number {
  const raw = (form[key] ?? "").replace(/[,$%\s]/g, "");
  if (!raw) {
    if (fallback !== undefined) return fallback;
    throw new FormError(`${LABEL[key] ?? key} is empty.`);
  }
  const v = Number(raw);
  if (!Number.isFinite(v)) throw new FormError(`${LABEL[key] ?? key.replace(/_/g, " ")}: “${form[key].slice(0, 30)}” is not a number.`);
  return v;
}

export function slug(name: string, taken: string[]): string {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 50) || "pilot";
  let out = base;
  for (let n = 2; taken.includes(out); n++) out = `${base}-${n}`;
  return out;
}

export function fromForm(f: Form, id: string): Pilot {
  if (!f.name?.trim()) throw new FormError("Give the pilot a name.");
  if (!f.team?.trim()) throw new FormError("Name the team that owns the pilot.");
  const comparison = (f.comparison || "none") as Pilot["comparison"];
  const hasControl = comparison === "random" || Boolean(f.control_units?.trim() && f.control_successes?.trim());
  return {
    id, name: f.name, team: f.team, unit_name: f.unit_name || "people", success_name: f.success_name || "successes",
    claim: num(f, "claim", 0), claim_basis: f.claim_basis ?? "", comparison,
    ai: { units: num(f, "ai_units"), successes: num(f, "ai_successes"), giveaways: num(f, "ai_giveaways", 0) },
    control: hasControl
      ? { units: num(f, "control_units"), successes: num(f, "control_successes"), giveaways: num(f, "control_giveaways", 0) }
      : null,
    annual_units: num(f, "annual_units"), value_kind: (f.value_kind || "orders") as Pilot["value_kind"],
    orders_per_success: f.orders_per_success?.trim() ? num(f, "orders_per_success") : null,
    minutes_per_success: num(f, "minutes_per_success", 0), hourly_cost: num(f, "hourly_cost", 0),
    budget_cut: num(f, "budget_cut", 0), run_cost: num(f, "run_cost", 0), setup_cost: num(f, "setup_cost", 0),
    build_weeks: num(f, "build_weeks", 0),
    safety: f.safety_name?.trim()
      ? { name: f.safety_name, checked: num(f, "safety_checked"), bad: num(f, "safety_bad"), limit_pct: num(f, "safety_limit_pct") }
      : null,
    takes_from: f.takes_from || null,
  };
}

/** A reading fills the numbers. What the reader typed stays; what an earlier reading filled in (`old`) goes. */
export function readingToForm(r: Reading, keep: Form, old: string[] = []): Form {
  const out: Form = { ...keep, value_kind: r.value_kind, comparison: "none" };
  for (const k of old) if (k !== "comparison") delete out[k];
  for (const [k, f] of Object.entries(r.fields)) out[k] = String(f.value);
  return out;
}

/** The form opens by itself when the note leaves out something the review cannot do without. */
export const needsHand = (f: Form) => ["name", "team", "ai_units", "ai_successes", "annual_units"].some((k) => !f[k]?.trim());

export function withPilot(desk: Desk, p: Pilot): Desk {
  const at = desk.pilots.findIndex((x) => x.id === p.id);
  return { ...desk, pilots: at < 0 ? [...desk.pilots, p] : desk.pilots.map((x, i) => (i === at ? p : x)) };
}

export function withoutPilot(desk: Desk, id: string): Desk {
  return {
    ...desk,
    pilots: desk.pilots.filter((p) => p.id !== id).map((p) => (p.takes_from === id ? { ...p, takes_from: null } : p)),
  };
}
