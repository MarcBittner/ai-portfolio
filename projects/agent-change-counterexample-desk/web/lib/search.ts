import { at, dayFrom, generate } from "./generate";
import { judge } from "./rules";
import { tally } from "./situations";
import type { Case, Engine, Order, RuleId, Settings, Trace, Violation } from "./types";

export interface Finding {
  rule: RuleId;
  /** How many of the cases tried break this rule. */
  hits: number;
  smallest: Case;
  trace: Trace;
  violations: Violation[];
}
export interface CheckResult { findings: Finding[]; tried: number; situations: Record<string, number> }
export interface Matter { change: string; passes: boolean }

const BATCH = 40;
/** Orders in one job for PHP: few enough that a slow phone ends the job long before a change counts as endless. */
const ORDERS_A_JOB = 400;

function jobs(cases: Case[]): Case[][] {
  const out: Case[][] = [];
  let orders = Infinity;
  for (const c of cases) {
    if (orders + c.orders.length > ORDERS_A_JOB || out.at(-1)!.length === BATCH) { out.push([]); orders = 0; }
    out.at(-1)!.push(c);
    orders += c.orders.length;
  }
  return out;
}

export async function check(
  engine: Engine, code: string, settings: Settings,
  plan: { seed: number; cases: number; onProgress?: (tried: number) => void },
): Promise<CheckResult> {
  return checkCases(engine, code, settings, generate(plan.seed, plan.cases), { onProgress: plan.onProgress });
}

export async function checkCases(
  engine: Engine, code: string, settings: Settings, cases: Case[],
  options: { keepValues?: boolean; onProgress?: (tried: number) => void } = {},
): Promise<CheckResult> {
  const failing = new Map<RuleId, { hits: number; first: Case; kind: string }>();
  let tried = 0;
  for (const batch of jobs(cases)) {
    const traces = await engine.runCases(code, batch);
    batch.forEach((c, n) => {
      const byRule = new Map(judge(c, traces[n]!, settings).reverse().map((v) => [v.rule, v.kind]));
      for (const [rule, kind] of byRule) {
        const known = failing.get(rule);
        if (!known) failing.set(rule, { hits: 1, first: c, kind });
        else {
          known.hits++;
          if (weight(c) < weight(known.first)) Object.assign(known, { first: c, kind });
        }
      }
    });
    options.onProgress?.(tried += batch.length);
  }

  const findings: Finding[] = [];
  for (const rule of ["own", "once", "open", "money", "cost"] as const) {
    const hit = failing.get(rule);
    if (!hit) continue;
    const smallest = await shrink(engine, code, hit.first, settings, rule, hit.kind, options.keepValues ?? false);
    const [trace] = await engine.runCases(code, [smallest]);
    const violations = judge(smallest, trace!, settings).filter((v) => v.rule === rule);
    findings.push({ rule, hits: hit.hits, smallest, trace: trace!, violations });
  }
  return { findings, tried: cases.length, situations: tally(cases) };
}

const weight = (c: Case) => c.orders.length * 10 + c.pageSize + (c.late ? 5 : 0);

/** Tries the simpler versions of the case in turn and keeps the first that still breaks the rule in the same way. */
async function shrink(
  engine: Engine, code: string, start: Case, settings: Settings, rule: RuleId, kind: string, keepValues: boolean,
): Promise<Case> {
  let best = start;
  for (let round = 0; round < 100; round++) {
    let next: Case | undefined;
    for (const options of jobs(smaller(best, keepValues))) {
      const traces = await engine.runCases(code, options);
      next = options.find((c, i) => judge(c, traces[i]!, settings).some((v) => v.rule === rule && v.kind === kind));
      if (next) break;
    }
    if (!next) return best;
    best = next;
  }
  return best;
}

const PLAIN_LINE = { quantity: 1, unitCents: 1000 };
const DISCOUNTS = [0, 1000, 500, 5000];

function smaller(c: Case, keepValues: boolean): Case[] {
  const out: Case[] = [];
  const n = c.orders.length;
  if (n > 3) {
    for (const part of [c.orders.slice(0, n >> 1), c.orders.slice(n >> 1)]) out.push({ ...c, orders: part });
  }
  if (c.late) out.push({ ...c, late: null });
  c.orders.forEach((_, i) => { if (n > 1) out.push({ ...c, orders: c.orders.filter((_, k) => k !== i) }); });
  if (c.pageSize > 1) {
    out.push({ ...c, pageSize: 1 });
    if (c.pageSize > n) out.push({ ...c, pageSize: n });
    out.push({ ...c, pageSize: c.pageSize - 1 });
  }
  if (keepValues) return out;

  const bare = (o: Order): Order => ({ ...o, discountBp: 0, invoice: `INV-${o.id}`, lines: [PLAIN_LINE] });
  const plain = tidy({ ...c, orders: c.orders.map(bare), late: c.late && bare(c.late) });
  const changed = [plain, tidy(c)];
  const edit = (i: number, patch: Partial<Order>) => changed.push({ ...c, orders: c.orders.map((o, k) => (k === i ? { ...o, ...patch } : o)) });
  c.orders.forEach((o, i) => {
    if (o.invoice === null) edit(i, { invoice: `INV-${o.id}` });
    const rank = DISCOUNTS.indexOf(o.discountBp);
    for (const d of rank < 0 ? DISCOUNTS : DISCOUNTS.slice(0, rank)) edit(i, { discountBp: d });
    o.lines.forEach((l, k) => {
      const line = (patch: Partial<typeof l>) => edit(i, { lines: o.lines.map((x, m) => (m === k ? { ...x, ...patch } : x)) });
      if (o.lines.length > 1) edit(i, { lines: o.lines.filter((_, m) => m !== k) });
      if (l.quantity > 1) line({ quantity: 1 });
      if (l.unitCents !== 1000) {
        line({ unitCents: 1000 });
        if (l.unitCents > 1) for (const cents of [l.unitCents >> 1, l.unitCents - 1]) line({ unitCents: cents });
      }
    });
  });
  const now = JSON.stringify(c);
  return [...out, ...changed.filter((x) => JSON.stringify(x) !== now)];
}

/** Numbers the orders 1, 2, 3 by time, puts different times a day apart and leaves equal times equal. */
function tidy(c: Case): Case {
  const times = [...new Set(c.orders.map((o) => o.placedAt))].sort();
  const orders = [...c.orders]
    .sort((a, b) => a.placedAt.localeCompare(b.placedAt) || a.id - b.id)
    .map((o, i) => ({
      ...o, id: i + 1, company: o.company === c.viewer ? o.company : 2,
      placedAt: dayFrom(times.indexOf(o.placedAt)), invoice: o.invoice === null ? null : `INV-${i + 1}`,
    }));
  const late = c.late && {
    ...c.late, id: orders.length + 1, placedAt: dayFrom(times.length), invoice: c.late.invoice === null ? null : `INV-${orders.length + 1}`,
  };
  return { ...c, orders, late };
}

/** Changes one thing in the smallest case at a time and asks the change again. The answers are the explanation. */
export async function whatMatters(engine: Engine, code: string, c: Case, rule: RuleId, settings: Settings): Promise<Matter[]> {
  const variants: { change: string; with: Case }[] = [];
  const sorted = [...c.orders].sort((a, b) => b.placedAt.localeCompare(a.placedAt) || b.id - a.id);
  const patch = (id: number, change: Partial<Order>): Case => ({ ...c, orders: c.orders.map((o) => (o.id === id ? { ...o, ...change } : o)) });

  sorted.slice(1).forEach((below, i) => {
    const above = sorted[i]!;
    if (above.placedAt !== below.placedAt) return;
    const older = new Set(sorted.slice(i + 1).map((o) => o.id));
    const orders = c.orders.map((o) => (older.has(o.id) ? { ...o, placedAt: at(Date.parse(`${o.placedAt.replace(" ", "T")}Z`) - 1000) } : o));
    variants.push({ change: `Put one second between order ${above.id} and order ${below.id}`, with: { ...c, orders } });
  });
  if (rule === "cost" && c.pageSize > 1) variants.push({ change: `Show ${c.pageSize - 1} orders a page`, with: { ...c, pageSize: c.pageSize - 1 } });
  else variants.push({ change: `Show ${c.pageSize + 1} orders a page`, with: { ...c, pageSize: c.pageSize + 1 } });
  if (c.late) variants.push({ change: "Let no new order arrive", with: { ...c, late: null } });
  for (const o of sorted) {
    if (o.company !== c.viewer) variants.push({ change: `Give order ${o.id} to the buyer's own company`, with: patch(o.id, { company: c.viewer }) });
    if (o.discountBp > 0) variants.push({ change: `Take the discount off order ${o.id}`, with: patch(o.id, { discountBp: 0 }) });
    if (o.invoice === null) variants.push({ change: `Give order ${o.id} an invoice`, with: patch(o.id, { invoice: `INV-${o.id}` }) });
  }
  const shown = variants.slice(0, 8);
  const traces = await engine.runCases(code, shown.map((v) => v.with));
  return shown.map((v, i) => ({ change: v.change, passes: !judge(v.with, traces[i]!, settings).some((x) => x.rule === rule) }));
}
