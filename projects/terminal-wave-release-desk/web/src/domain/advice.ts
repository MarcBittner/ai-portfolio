import { toCsv } from "./csv";
import { isoDay, showDay, weekStart } from "./dates";
import type { ActivityRow, Inbound, RegisterRow, Standard, WarehouseFile } from "./files";
import {
  HORIZON, type PinnedPlan, type PlanInput, type Reason, type Wave, freeStock, planWithPins, reasonsAgainst, reserveFor, solve, unitsOf,
} from "./plan";
import { CAUSES, type Code, type Decisions, type Reconciled, type Repairable, reconcile, repairable, supplyByWeek } from "./reconcile";
import { FIX_KINDS, FIX_NAMES, type FixKind, type Rules } from "./rules";

export interface Data {
  today: number;
  warehouse: WarehouseFile;
  register: RegisterRow[];
  activity: ActivityRow[];
  waves: Wave[];
  standards: Record<string, Standard>;
  inbound: Inbound[];
}

export interface FixAdvice {
  kind: FixKind;
  ordered: boolean;
  units: number;
  weeks: number;
  fee: number;
  saves: number;
}
export interface Board {
  stock: Reconciled;
  input: PlanInput;
  plan: PinnedPlan;
  release: Wave[];
  held: { wave: Wave; week: number | null; reasons: Reason[] }[];
  onTotal: { release: Wave[]; short: number };
  fixes: FixAdvice[];
  best: { kinds: FixKind[]; fee: number; cost: number };
  shelf: Record<string, number[]>;
}

const union = (a: FixKind[], b: FixKind[]) => FIX_KINDS.filter((k) => a.includes(k) || b.includes(k));
const within = (g: Repairable, kinds: FixKind[]) => g.kinds.every((k) => kinds.includes(k));

export function feeFor(groups: Repairable[], kinds: FixKind[], rules: Rules): number {
  return groups.filter((g) => within(g, kinds)).reduce((s, g) => s + g.count * g.kinds.reduce((t, k) => t + rules.fixes[k].fee, 0), 0);
}

function planInput(data: Data, rules: Rules, shelf: Record<string, number[]>): PlanInput {
  const supply: Record<string, number[]> = {};
  const add = (model: string, week: number, n: number) => {
    if (week <= HORIZON) (supply[model] ??= Array<number>(HORIZON + 1).fill(0))[week] += n;
  };
  for (const [model, weeks] of Object.entries(shelf)) weeks.forEach((n, w) => add(model, w, n));
  for (const o of data.inbound) add(o.model, o.week, o.units);
  return {
    waves: data.waves, supply,
    models: Object.fromEntries(Object.values(data.standards).map((s) => [s.model, {
      swapsPerWeek: s.swapsPerWeek, reserve: reserveFor(s.swapsPerWeek, s.resupplyWeeks, rules.cover),
    }])),
    stagingPerWeek: rules.stagingPerWeek, confirmShare: rules.confirmShare, confirmPace: rules.confirmPace,
  };
}

function shelfWith(usable: Record<string, number>, groups: Repairable[], kinds: FixKind[], rules: Rules): Record<string, number[]> {
  const out: Record<string, number[]> = {};
  const add = (model: string, week: number, n: number) => {
    if (week <= HORIZON) (out[model] ??= Array<number>(HORIZON + 1).fill(0))[week] += n;
  };
  for (const [model, n] of Object.entries(usable)) add(model, 1, n);
  for (const g of groups) if (within(g, kinds)) add(g.model, 1 + Math.max(...g.kinds.map((k) => rules.fixes[k].weeks)), g.count);
  return out;
}

export function evaluate(data: Data, rules: Rules, decisions: Decisions, pins: Record<string, number>): Board {
  const stock = reconcile({ ...data, rules, decisions });
  const input = planInput(data, rules, supplyByWeek(stock));
  const plan = planWithPins(input, pins);

  const usable = Object.fromEntries(Object.entries(stock.models).map(([m, c]) => [m, c.usable]));
  const reported = Object.fromEntries(Object.entries(stock.models).map(([m, c]) => [m, Array.from({ length: HORIZON + 1 }, (_, w) => (w === 1 ? c.reported : 0))]));
  const groups = repairable(stock);

  const seen = new Map<string, number>();
  const costWith = (kinds: FixKind[]) => {
    const id = kinds.join();
    if (!seen.has(id)) {
      const p = solve(planInput(data, rules, shelfWith(usable, groups, kinds, rules)), plan.pins);
      seen.set(id, p ? p.cost : Infinity);
    }
    return seen.get(id)!;
  };
  const ordered = FIX_KINDS.filter((k) => decisions.fixes.includes(k));
  const fixes = FIX_KINDS.map((kind): FixAdvice => {
    const on = union(ordered, [kind]);
    const off = ordered.filter((k) => k !== kind);
    return {
      kind, ordered: ordered.includes(kind),
      units: groups.filter((g) => g.kinds.includes(kind) && within(g, on)).reduce((s, g) => s + g.count, 0),
      weeks: rules.fixes[kind].weeks,
      fee: feeFor(groups, on, rules) - feeFor(groups, off, rules),
      saves: costWith(off) - costWith(on),
    };
  });
  let best = { kinds: ordered, fee: feeFor(groups, ordered, rules), cost: costWith(ordered) };
  for (let mask = 1; mask < 1 << FIX_KINDS.length; mask++) {
    const kinds = union(ordered, FIX_KINDS.filter((_, i) => mask & (1 << i)));
    const fee = feeFor(groups, kinds, rules), cost = costWith(kinds);
    if (fee + cost < best.fee + best.cost) best = { kinds, fee, cost };
  }

  const trusting = solve(planInput(data, rules, reported))!;
  const trusted = data.waves.filter((w) => trusting.weeks[w.id] === 1);
  const need: Record<string, number> = {};
  for (const w of trusted) for (const [m, n] of Object.entries(w.needs)) need[m] = (need[m] ?? 0) + n;
  const short = Object.entries(need).reduce((s, [m, n]) => s + Math.max(0, n - Math.max(0, freeStock(input, m)[1])), 0);

  const shelf: Record<string, number[]> = {};
  for (const m of Object.keys(input.models)) {
    shelf[m] = freeStock(input, m).map((free, w) => w === 0 ? 0 : free + input.models[m].reserve
      - data.waves.filter((x) => plan.weeks[x.id] !== null && plan.weeks[x.id]! <= w).reduce((s, x) => s + (x.needs[m] ?? 0), 0));
  }
  return {
    stock, input, plan, fixes, best, shelf,
    release: data.waves.filter((w) => plan.weeks[w.id] === 1),
    held: data.waves.filter((w) => w.promisedWeek === 1 && plan.weeks[w.id] !== 1)
      .map((wave) => ({ wave, week: plan.weeks[wave.id], reasons: reasonsAgainst(input, plan.weeks, wave.id, 1) })),
    onTotal: { release: trusted, short },
  };
}

const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const list = (xs: string[]): string => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
export const needsText = (w: Wave): string => Object.entries(w.needs).map(([m, n]) => `${n} ${m}`).join(" + ");

export function openIncidents(b: Board, d: Decisions) {
  return b.stock.units.filter((u) => u.findings.length && CAUSES[u.findings[0].code].owner === "Security" && u.findings[0].code !== "flagged-on-shelf" && !d.blocked.includes(u.serial));
}

export function releaseNote(data: Data, b: Board, d: Decisions): string {
  const total = (k: "reported" | "usable") => Object.values(b.stock.models).reduce((s, m) => s + m[k], 0);
  const when = (w: number | null) => (w === null ? `not in the next ${HORIZON} weeks` : `week of ${weekStart(data.today, w)}`);
  const lines = [
    `Terminal release, week of ${showDay(data.today)}`,
    "",
    `The warehouse reports ${total("reported")} terminals ready. ${total("usable")} are proven by serial number.`,
    "",
    "Release now:",
    ...(b.release.length ? b.release.map((w) => `- ${w.id}: ${needsText(w)}, ${w.merchants} merchants`) : ["- nothing"]),
    "",
    "Later:",
  ];
  for (const w of data.waves) {
    const week = b.plan.weeks[w.id];
    if (week === 1) continue;
    const late = week === null || week > w.promisedWeek;
    const pin = b.plan.pins[w.id] ? ", set by hand" : "";
    lines.push(`- ${w.id}: ${when(week)}${late ? `, promised for ${showDay(data.today + (w.promisedWeek - 1) * 7)}` : ""}${pin}`);
    if (late) for (const r of reasonsAgainst(b.input, b.plan.weeks, w.id, w.promisedWeek)) lines.push(`  ${r.text}`);
  }
  lines.push("", `Cost of delay in this plan: ${money(b.plan.cost)}`);
  const on = b.fixes.filter((f) => f.ordered);
  if (on.length) lines.push("", "Fixes to order:", ...on.map((f) => `- ${FIX_NAMES[f.kind]}: ${f.units} units, ${money(f.fee)}, ${f.weeks} week${f.weeks === 1 ? "" : "s"}`));
  const open = openIncidents(b, d);
  const done = b.stock.units.filter((u) => d.blocked.includes(u.serial) && u.findings.length);
  if (open.length + done.length) {
    lines.push("", "Security cases:");
    for (const u of [...open, ...done]) lines.push(`- ${u.serial} (${u.model}): ${u.findings[0].text}. ${done.includes(u) ? "Marked as blocked." : `OPEN: ${CAUSES[u.findings[0].code].action}.`}`);
  }
  return `${lines.join("\n")}\n`;
}

/** Everything another desk must act on, one line per serial. */
export function requestCsv(data: Data, b: Board, d: Decisions): string {
  const rows: (string | number)[][] = [["for", "serial", "model", "finding", "evidence", "what_to_do", "status", "report_date"]];
  const status = (code: Code, blocked: boolean) => {
    const how = CAUSES[code].resolve;
    if (blocked) return "marked as blocked";
    return how && how !== "count" && d.fixes.includes(how) ? "ordered" : "open";
  };
  for (const u of b.stock.units) {
    for (const f of u.findings) {
      const c = CAUSES[f.code];
      rows.push([c.owner, u.serial, u.model, c.name, f.text, c.action, status(f.code, d.blocked.includes(u.serial)), isoDay(data.today)]);
    }
  }
  for (const x of data.warehouse.unreadable) {
    rows.push(["Warehouse", x.raw, x.model, CAUSES.unreadable.name, `line ${x.line} of the warehouse report`, CAUSES.unreadable.action, "open", isoDay(data.today)]);
  }
  return toCsv(rows);
}

export { unitsOf, money };
