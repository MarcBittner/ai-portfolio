import { createHash } from "node:crypto";
import { PaperBroker, value, type Fault, type Order } from "./broker.ts";
import { duplicates, execute, executeNaive, writeIntents, type Journal, type RunResult } from "./executor.ts";
import type { Llm } from "./llm.ts";
import { plan, planHash, type Holding, type Plan } from "./planner.ts";
import { BY_SYM } from "./universe.ts";

export const BUDGET_CENTS = 1_000_000;
const DRIFT_BPS = 400;
const AUTO_TRADE_BPS = 500;
const MIN_ORDER_CENTS = 500;
const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

export const SCENARIOS: Record<string, { faults: (Fault | null)[]; lookupDown?: number }> = {
  clean: { faults: [] },
  flaky: { faults: ["timeout_after_accept", "unavailable", null, "partial", "reject"] },
  crash: { faults: [null, "crash_after_accept"] },
  blackout: { faults: [null, "timeout_after_accept"], lookupDown: 1 },
};

export class Refused extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

export interface Check {
  day: string; headline: string | null; moves: string[]; verdict: "hold" | "auto" | "needs approval";
  note: string; noteSource: string; log: string[];
}

export interface Take {
  id: string; text: string; plan: Plan; approvedHash: string | null; runId: string | null;
  broker: PaperBroker; journal: Journal; prices: Map<string, number>; day: number; checks: Check[];
  pending: Holding[] | null; lastRun: RunResult | null;
}

const price = (t: Take, sym: string) => t.prices.get(sym) ?? BY_SYM.get(sym)!.priceCents;

export async function createTake(text: string, llm: Llm | null, visitor = ""): Promise<Take> {
  const clean = text.trim();
  if (clean.length < 8 || clean.length > 400) throw new Refused(400, "A take is 8 to 400 characters.");
  return {
    id: createHash("sha256").update(`${visitor}|${clean}|${Math.random()}`).digest("hex").slice(0, 10),
    text: clean, plan: await plan(clean, llm, visitor), approvedHash: null, runId: null,
    broker: new PaperBroker(BUDGET_CENTS), journal: { events: [] }, prices: new Map(), day: 0,
    checks: [], pending: null, lastRun: null,
  };
}

function equity(t: Take): number {
  let total = t.broker.cashCents;
  for (const [sym, q] of t.broker.positions) total += value(q, price(t, sym));
  return total;
}

export function ordersFor(t: Take, holdings: Holding[]): Omit<Order, "clientOrderId">[] {
  const total = equity(t);
  const syms = new Set([...holdings.map((h) => h.sym), ...t.broker.positions.keys()]);
  const out: Omit<Order, "clientOrderId">[] = [];
  for (const sym of syms) {
    const target = Math.floor((total * (holdings.find((h) => h.sym === sym)?.weightBps ?? 0)) / 10_000);
    const p = price(t, sym);
    const diff = target - value(t.broker.positions.get(sym) ?? 0, p);
    const held = t.broker.positions.get(sym) ?? 0;
    const exit = target === 0 && held > 0;
    if (!exit && Math.abs(diff) < MIN_ORDER_CENTS) continue;
    const qtyMilli = exit ? held : Math.floor((Math.abs(diff) * 1000) / p);
    out.push({ sym, side: diff > 0 ? "buy" : "sell", qtyMilli, priceCents: p });
  }
  return out;
}

/** The approval names the exact basket the person saw. */
export function approve(t: Take, hash: string): void {
  if (t.plan.status !== "ok") throw new Refused(409, "There is no basket to approve.");
  const current = t.pending ? planHash(t.pending) : t.plan.hash;
  if (hash !== current) throw new Refused(409, "The basket changed since you saw it. Review it again.");
  if (t.pending) {
    t.plan = { ...t.plan, holdings: t.pending, hash: current, cashBps: 10_000 - t.pending.reduce((s, h) => s + h.weightBps, 0) };
    t.pending = null;
  }
  t.approvedHash = current;
}

export function runOrders(t: Take, scenario: string): RunResult {
  if (!t.approvedHash || t.approvedHash !== t.plan.hash) throw new Refused(403, "No orders without approval of this exact basket.");
  const s = SCENARIOS[scenario];
  if (!s) throw new Refused(400, "unknown scenario");
  const runId = `${t.id}:${t.approvedHash}`;
  t.runId = runId;
  writeIntents(t.journal, runId, ordersFor(t, t.plan.holdings));
  t.broker.inject(s.faults, s.lookupDown);
  t.lastRun = execute(t.journal, t.broker, runId);
  return t.lastRun;
}

export function resume(t: Take): RunResult {
  if (!t.runId) throw new Refused(409, "Nothing to resume.");
  t.broker.inject([]);
  t.lastRun = execute(t.journal, t.broker, t.runId);
  return t.lastRun;
}

/** Same faults against a fresh paper account, using retry-and-restart with no journal. */
export function naiveComparison(t: Take, scenario: string) {
  const s = SCENARIOS[scenario];
  if (t.plan.status !== "ok" || !s) throw new Refused(409, "Needs a basket and a known scenario.");
  const broker = new PaperBroker(BUDGET_CENTS * 2);
  const fresh = { ...t, broker: new PaperBroker(BUDGET_CENTS), prices: new Map<string, number>() };
  const orders = ordersFor(fresh, t.plan.holdings);
  broker.inject(s.faults);
  const first = executeNaive(broker, "naive", orders);
  if (first.outcome === "crashed") executeNaive(broker, "naive", orders);
  const spent = BUDGET_CENTS * 2 - broker.cashCents;
  return { brokerOrders: broker.orders.length, intended: orders.length, duplicates: duplicates(broker), spentCents: spent, budgetCents: BUDGET_CENTS };
}

const unit = (key: string) => createHash("sha256").update(key).digest().readUInt32BE(0) / 0xffffffff;

export function noteIsGrounded(note: string, facts: string): boolean {
  const numbers = (s: string): string[] => s.match(/\d+(\.\d+)?/g) ?? [];
  const allowed = new Set(numbers(facts));
  const syms = (s: string) => s.match(/\b[A-Z]{4}\b/g) ?? [];
  const known = new Set(syms(facts));
  // Right numbers can still carry a wrong claim: no movement words the facts lack, and a drift figure stays a drift.
  const moved = /\b(declin|drop|fell|fall|rose|ris|gain|loss|lost|increas|decreas|surg|plung)\w*/gi;
  if ((note.match(moved) ?? []).some((w) => !facts.toLowerCase().includes(w.toLowerCase()))) return false;
  const drift = facts.match(/drift (\d+\.\d+)/i)?.[1];
  if (drift && numbers(note).includes(drift) && !/drift/i.test(note)) return false;
  return note.length > 0 && note.length < 280 && numbers(note).every((n) => allowed.has(n)) && syms(note).every((x) => known.has(x));
}

/** The weekday job: move prices, compare against the approved basket, act only inside the mandate. */
export async function weekdayCheck(t: Take, llm: Llm | null, visitor = ""): Promise<Check> {
  if (!t.lastRun) throw new Refused(409, "Place the orders first.");
  if (t.lastRun.outcome !== "complete") throw new Refused(409, "The last run has an unsettled order. Resume it first.");
  if (t.pending) throw new Refused(409, "A rebalance is waiting for your approval.");
  t.day++;
  const day = WEEKDAYS[t.day % 5]!;
  for (const h of t.plan.holdings) {
    t.prices.set(h.sym, Math.round(price(t, h.sym) * (1 + (unit(`${h.sym}|${t.day}`) - 0.5) * 0.04)));
  }
  let headline: string | null = null;
  let dropped: string | null = null;
  if (t.day === 2) {
    const top = t.plan.holdings[0]!.sym;
    t.prices.set(top, Math.round(price(t, top) * 0.8));
    headline = `${BY_SYM.get(top)!.name} (${top}) says it is leaving the ${BY_SYM.get(top)!.theme} business.`;
    dropped = top;
  }
  let target = t.plan.holdings;
  if (dropped) {
    const rest = t.plan.holdings.filter((h) => h.sym !== dropped);
    const gone = t.plan.holdings.find((h) => h.sym === dropped)!.weightBps;
    const sum = rest.reduce((s, h) => s + h.weightBps, 0);
    target = rest.map((h) => ({ ...h, weightBps: Math.min(3000, h.weightBps + Math.floor((gone * h.weightBps) / sum)) }));
  }
  const total = equity(t);
  const moves: string[] = [];
  let maxDrift = 0;
  for (const h of t.plan.holdings) {
    const now = Math.round((value(t.broker.positions.get(h.sym) ?? 0, price(t, h.sym)) * 10_000) / total);
    const drift = Math.abs(now - h.weightBps);
    maxDrift = Math.max(maxDrift, drift);
    moves.push(`${h.sym} ${(now / 100).toFixed(1)}% (target ${(h.weightBps / 100).toFixed(1)}%)`);
  }
  const orders = ordersFor(t, target);
  const turnover = Math.round((orders.reduce((s, o) => s + value(o.qtyMilli, o.priceCents), 0) * 10_000) / total);
  let verdict: Check["verdict"] = "hold";
  let log: string[] = [];
  if (dropped || (maxDrift > DRIFT_BPS && turnover > AUTO_TRADE_BPS)) {
    verdict = "needs approval";
    t.pending = target;
  } else if (maxDrift > DRIFT_BPS) {
    verdict = "auto";
    const runId = `${t.id}:${t.approvedHash}:day${t.day}`;
    t.runId = runId;
    writeIntents(t.journal, runId, orders);
    t.lastRun = execute(t.journal, t.broker, runId);
    log = t.lastRun.log;
  }
  const facts = [
    headline ?? "No news on any holding.",
    `Largest drift ${(maxDrift / 100).toFixed(1)} percentage points.`,
    verdict === "needs approval" ? `A trade of ${(turnover / 100).toFixed(1)}% of the account is proposed and waits for approval.`
      : verdict === "auto" ? `A small rebalance of ${(turnover / 100).toFixed(1)}% was placed within the standing limit.`
      : "No trade.",
  ].join(" ");
  let note = facts;
  let noteSource = "template";
  if (llm) {
    try {
      const r = await llm("Rewrite these facts as one or two plain sentences to an investor. Add no numbers, names or advice.", facts, 70, visitor);
      if (r.tier !== "offline" && noteIsGrounded(r.text.trim(), facts)) { note = r.text.trim(); noteSource = r.label; }
      else noteSource = r.tier === "offline" ? "template (no model available)" : "template (model sentence failed the fact check)";
    } catch {
      noteSource = "template (model call failed)";
    }
  }
  const check: Check = { day: `${day}, check ${t.day}`, headline, moves, verdict, note, noteSource, log };
  t.checks.push(check);
  return check;
}

export function view(t: Take) {
  const holdings = t.pending ?? t.plan.holdings;
  return {
    id: t.id, text: t.text,
    plan: { ...t.plan, holdings: holdings.map((h) => ({ ...h, name: BY_SYM.get(h.sym)!.name })) },
    approveHash: t.pending ? planHash(t.pending) : t.plan.hash,
    approved: !t.pending && t.approvedHash === t.plan.hash && t.plan.status === "ok",
    rebalancePending: t.pending !== null,
    lastRun: t.lastRun,
    account: {
      budgetCents: BUDGET_CENTS, cashCents: t.broker.cashCents, equityCents: equity(t),
      positions: [...t.broker.positions].filter(([, q]) => q > 0).map(([sym, q]) => ({ sym, qty: q / 1000, valueCents: value(q, price(t, sym)) })),
      brokerOrders: t.broker.orders.length, duplicates: duplicates(t.broker),
    },
    journal: t.journal.events.map((e) => e.kind === "intent" ? `intent ${e.order.clientOrderId}` :
      e.kind === "submitting" ? `submitting ${e.clientOrderId} attempt ${e.attempt}` :
      e.kind === "unknown" ? `unknown ${e.clientOrderId}: ${e.why}` : `done ${e.clientOrderId} ${e.status} via ${e.via}`),
    checks: t.checks,
  };
}
