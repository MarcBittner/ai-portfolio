import { type Nurse, type Shift, type Unit, type UnitId } from "./domain.ts";

export const SHIFT_HOURS = 12;
export const AGENCY_HOURLY = 125;
export const AGENCY_MAX_PER_SHIFT = 2;

export type Change =
  | { type: "census"; unit: UnitId; delta: number }
  | { type: "one_to_one"; unit: UnitId; delta: number }
  | { type: "call_out"; nurseId: string };

/** One accepted choice. It is checked again on replay, so a client cannot invent one. */
export interface Decision {
  type: "decision";
  unit: UnitId;
  optionId: string;
  preset: PresetId;
  reason: string;
}

export type ShiftEvent = Change | Decision | { type: "new_shift" };

export const PRESETS = {
  balanced: { label: "Balanced", cost: 1, speed: 1, fairness: 1 },
  cost: { label: "Cost first", cost: 3, speed: 0.5, fairness: 0.5 },
  staff: { label: "Staff first", cost: 0.4, speed: 0.7, fairness: 3 },
} as const;
export type PresetId = keyof typeof PRESETS;

export type Kind = "float" | "call_in" | "agency";

export interface Block {
  rule: string;
  /** hard rules cannot be overridden; policy rules can, with a written reason */
  level: "hard" | "policy";
  text: string;
}

export interface Option {
  id: string;
  kind: Kind;
  unit: UnitId;
  nurseId: string | null;
  who: string;
  from: UnitId | null;
  extraCost: number;
  arrivesInMin: number;
  blocks: Block[];
  penalties: { label: string; points: number }[];
  score: number;
}

export type Authority = "auto" | "manager" | "director";

export interface Action {
  option: Option;
  authority: Authority;
  authorityWhy: string;
  why: string[];
  insteadOf: string | null;
}

export interface UnitPlan {
  unit: Unit;
  need: number;
  have: number;
  gap: number;
  status: "ok" | "short" | "unsafe";
  actions: Action[];
  uncovered: number;
  options: Option[];
}

export function applyChanges(shift: Shift, changes: readonly Change[]): Shift {
  const next: Shift = structuredClone(shift);
  for (const c of changes) {
    if (c.type === "call_out") {
      const n = next.nurses.find((x) => x.id === c.nurseId);
      if (n) n.status = "called_out";
      continue;
    }
    const u = next.units.find((x) => x.id === c.unit)!;
    if (c.type === "census") u.census = Math.max(0, Math.min(60, u.census + c.delta));
    else u.oneToOne = Math.max(0, u.oneToOne + c.delta);
    u.oneToOne = Math.min(u.oneToOne, u.census);
  }
  return next;
}

export const isAgency = (n: Nurse): boolean => n.id.startsWith("agency-");

export const required = (u: Unit): number => u.oneToOne + Math.ceil((u.census - u.oneToOne) / u.ratio);

export const staffed = (nurses: readonly Nurse[], unit: UnitId): Nurse[] =>
  nurses.filter((n) => n.status === "on_shift" && (n.placedAt ?? n.home) === unit && !n.orienting);

function floatOption(shift: Shift, n: Nurse, target: Unit, spare: Record<string, number>): Option {
  const source = shift.units.find((u) => u.id === n.home)!;
  const blocks: Block[] = [];
  if (!n.skills.includes(target.id))
    blocks.push({ rule: "competency", level: "hard", text: `Not signed off for ${target.name}` });
  if (spare[source.id] < 1)
    blocks.push({ rule: "source-ratio", level: "hard", text: `${source.name} would drop below its 1:${source.ratio} ratio` });
  if (n.orienting)
    blocks.push({ rule: "orientation", level: "policy", text: "Still in orientation; policy says do not float" });
  if (n.floatedLastShift)
    blocks.push({ rule: "float-rotation", level: "policy", text: "Floated last shift; rotation says it is someone else's turn" });
  return {
    id: `float:${n.id}:${target.id}`, kind: "float", unit: target.id, nurseId: n.id, who: n.name, from: n.home,
    extraCost: 0, arrivesInMin: 15, blocks, penalties: [], score: 0,
  };
}

function callInOption(n: Nurse, target: Unit): Option {
  const blocks: Block[] = [];
  if (!n.skills.includes(target.id))
    blocks.push({ rule: "competency", level: "hard", text: `Not signed off for ${target.name}` });
  if (n.restHours < 10)
    blocks.push({ rule: "rest", level: "hard", text: `Only ${n.restHours} h since last shift; 10 h minimum` });
  if (n.hoursThisWeek + SHIFT_HOURS > 60)
    blocks.push({ rule: "weekly-cap", level: "hard", text: `Would reach ${n.hoursThisWeek + SHIFT_HOURS} h this week; cap is 60` });
  const overtime = Math.max(0, Math.min(SHIFT_HOURS, n.hoursThisWeek + SHIFT_HOURS - 40));
  return {
    id: `call_in:${n.id}:${target.id}`, kind: "call_in", unit: target.id, nurseId: n.id, who: n.name, from: null,
    extraCost: Math.round(n.hourly * (SHIFT_HOURS + overtime * 0.5)), arrivesInMin: 90, blocks, penalties: [], score: 0,
  };
}

function agencyOption(target: Unit, slot: number): Option {
  return {
    id: `agency:${slot}:${target.id}`, kind: "agency", unit: target.id, nurseId: null, who: "Agency nurse", from: null,
    extraCost: AGENCY_HOURLY * SHIFT_HOURS, arrivesInMin: 240, blocks: [], penalties: [], score: 0,
  };
}

function score(o: Option, shift: Shift, spare: Record<string, number>, preset: PresetId): Option {
  const w = PRESETS[preset];
  const n = shift.nurses.find((x) => x.id === o.nurseId);
  const penalties: Option["penalties"] = [];
  const add = (label: string, points: number) => {
    if (points >= 0.5) penalties.push({ label, points: Math.round(points) });
  };
  add("extra cost", (o.extraCost / 40) * w.cost);
  add("time to arrive", (o.arrivesInMin / 6) * w.speed);
  if (o.kind === "float" && n) {
    add("float burden this month", n.floatsThisMonth * 6 * w.fairness);
    add("pulled off home unit", 6 * w.fairness);
    if (spare[n.home] === 1) add("leaves home unit with no spare", 10);
  }
  if (o.kind === "call_in" && n) add("hours already worked", (Math.max(0, n.hoursThisWeek - 24) / 2) * w.fairness);
  if (o.kind === "agency") add("unfamiliar with the unit", 25);
  return { ...o, penalties, score: penalties.reduce((s, p) => s + p.points, 0) };
}

function options(shift: Shift, target: Unit, spare: Record<string, number>, taken: Set<string>, preset: PresetId): Option[] {
  const out: Option[] = [];
  for (const n of shift.nurses) {
    if (taken.has(n.id) || n.placedAt || n.status === "called_out") continue;
    if (n.status === "off") out.push(callInOption(n, target));
    else if (n.home !== target.id) out.push(floatOption(shift, n, target, spare));
  }
  const booked = shift.nurses.filter(isAgency).length + [...taken].filter((id) => id.startsWith("agency:")).length;
  if (booked < AGENCY_MAX_PER_SHIFT) out.push(agencyOption(target, booked));
  return out
    .map((o) => score(o, shift, spare, preset))
    .sort((a, b) => a.blocks.length - b.blocks.length || a.score - b.score || a.id.localeCompare(b.id));
}

function authority(o: Option, spare: Record<string, number>, target: Unit): [Authority, string] {
  if (o.kind === "agency") return ["director", "Agency spend needs a director's sign-off"];
  if (o.kind === "call_in") return ["manager", "Calling someone in on their day off spends money and goodwill"];
  if (target.ratio <= 2) return ["manager", "Moves into critical care always get a human check"];
  if (spare[o.from!] < 2) return ["manager", "The sending unit is left with no spare nurse"];
  return ["auto", "Same-cost move, sending unit keeps a spare: safe to run and notify"];
}

function explain(o: Option, shift: Shift, spare: Record<string, number>, target: Unit): string[] {
  const n = shift.nurses.find((x) => x.id === o.nurseId);
  if (!n) return ["No internal nurse passes every rule", `$${o.extraCost.toLocaleString("en-US")} for the shift, about ${o.arrivesInMin / 60} h to arrive`];
  const lines = [`Signed off for ${target.name}`];
  if (o.kind === "float") {
    const src = shift.units.find((u) => u.id === n.home)!;
    lines.push(`${src.name} still meets its ratio after the move (${spare[src.id] - 1} spare)`);
    lines.push(`No extra cost, on the unit in ${o.arrivesInMin} min, floated ${n.floatsThisMonth} time(s) this month`);
  } else {
    lines.push(`${n.restHours} h rested, ${n.hoursThisWeek} h worked this week`);
    lines.push(`$${o.extraCost.toLocaleString("en-US")} for the shift, about ${o.arrivesInMin} min to arrive`);
  }
  return lines;
}

const kindPhrase = (o: Option): string =>
  o.kind === "float" ? `floating ${o.who}` : o.kind === "call_in" ? `calling in ${o.who}` : "booking agency";

export function plan(shift: Shift, preset: PresetId = "balanced"): UnitPlan[] {
  const spare: Record<string, number> = {};
  for (const u of shift.units) spare[u.id] = staffed(shift.nurses, u.id).length - required(u);
  const taken = new Set<string>();

  // Tightest ratios first: a nurse who can cover critical care is not spent on a lighter unit.
  const order = [...shift.units].sort((a, b) => a.ratio - b.ratio);
  const byUnit = new Map<UnitId, UnitPlan>();
  for (const u of order) {
    const need = required(u);
    const have = staffed(shift.nurses, u.id).length;
    const gap = Math.max(0, need - have);
    const first = gap ? options(shift, u, spare, taken, preset) : [];
    const actions: Action[] = [];
    for (let i = 0; i < gap; i++) {
      const ranked = options(shift, u, spare, taken, preset);
      const best = ranked.find((o) => o.blocks.length === 0);
      if (!best) break;
      const runnerUp = ranked.find((o) => o.blocks.length === 0 && o.id !== best.id && o.kind !== best.kind);
      const [auth, authWhy] = authority(best, spare, u);
      actions.push({
        option: best, authority: auth, authorityWhy: authWhy,
        why: explain(best, shift, spare, u),
        insteadOf: runnerUp
          ? `Beat ${kindPhrase(runnerUp)} (penalty ${runnerUp.score} vs ${best.score}, lower is better; $${runnerUp.extraCost.toLocaleString("en-US")}, ${runnerUp.arrivesInMin} min)`
          : null,
      });
      taken.add(best.nurseId ?? best.id);
      if (best.from) spare[best.from] -= 1;
    }
    byUnit.set(u.id, {
      unit: u, need, have, gap,
      status: gap === 0 ? "ok" : gap >= 2 || u.ratio <= 2 ? "unsafe" : "short",
      actions, uncovered: gap - actions.length, options: first,
    });
  }
  return shift.units.map((u) => byUnit.get(u.id)!);
}

export type Verdict =
  | { ok: true; option: Option; followedEngine: boolean }
  | { ok: false; reason: string; rules: Block[] };

export function decide(shift: Shift, preset: PresetId, unit: UnitId, optionId: string, reason: string): Verdict {
  const p = plan(shift, preset).find((x) => x.unit.id === unit)!;
  if (!p.gap) return { ok: false, reason: "This gap is already filled.", rules: [] };
  const recommended = p.actions.find((a) => a.option.id === optionId);
  if (recommended) return { ok: true, option: recommended.option, followedEngine: true };
  const option = p.options.find((o) => o.id === optionId);
  if (!option) return { ok: false, reason: "That option is not available on this shift.", rules: [] };
  const hard = option.blocks.filter((b) => b.level === "hard");
  if (hard.length) return { ok: false, reason: "A safety rule blocks this. It cannot be overridden here.", rules: hard };
  if (reason.trim().length < 10)
    return { ok: false, reason: "An override needs a written reason (10 characters or more).", rules: option.blocks };
  return { ok: true, option, followedEngine: false };
}

function place(shift: Shift, o: Option): Shift {
  const next: Shift = structuredClone(shift);
  const n = next.nurses.find((x) => x.id === o.nurseId);
  if (n) Object.assign(n, { status: "on_shift", placedAt: o.unit });
  else {
    const number = next.nurses.filter(isAgency).length + 1;
    next.nurses.push({
      id: `agency-${number}`, name: `Agency nurse ${number}`, home: o.unit, skills: [o.unit], status: "on_shift",
      hoursThisWeek: 0, restHours: 24, floatsThisMonth: 0, floatedLastShift: false, orienting: false,
      hourly: AGENCY_HOURLY, placedAt: o.unit,
    });
  }
  return next;
}

export interface LogEntry {
  unit: UnitId;
  option: Option;
  reason: string;
  followedEngine: boolean;
  /** made on a shift that has since been started over */
  earlier: boolean;
}

export class DecisionRefused extends Error {}

/** Rebuilds the shift in the order things happened: a decision is judged on the shift as it was then. */
export function replay(start: Shift, events: readonly ShiftEvent[]): { shift: Shift; log: LogEntry[] } {
  let shift = start;
  let log: LogEntry[] = [];
  for (const e of events) {
    if (e.type === "new_shift") {
      shift = start;
      log = log.map((x) => ({ ...x, earlier: true }));
    } else if (e.type === "decision") {
      const v = decide(shift, e.preset, e.unit, e.optionId, e.reason);
      if (!v.ok) throw new DecisionRefused(v.reason);
      shift = place(shift, v.option);
      log.push({ unit: e.unit, option: v.option, reason: v.followedEngine ? "" : e.reason, followedEngine: v.followedEngine, earlier: false });
    } else shift = applyChanges(shift, [e]);
  }
  return { shift, log };
}
