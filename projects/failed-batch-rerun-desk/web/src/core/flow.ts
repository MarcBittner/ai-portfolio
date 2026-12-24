import { type Mishap, type Result, count, othersAt, run } from "./run";
import { triage } from "./triage";
import type { Item, Ledger, Row, Setup } from "./types";

export type State = { rows: Row[]; found: string[]; asked: string[]; saved: string[] | null; start: number; closed: string[] };

/** The practice account. For the reader's own data nobody knows what was saved, so the worst is assumed: each lost call was. */
export function ledgerFor(state: State, items: Item[]): Ledger {
  const have = new Map<string, number>();
  if (state.saved) for (const k of state.saved) have.set(k, (have.get(k) ?? 0) + 1);
  else for (const i of items) if (i.action === "done" || i.group === "lookup") have.set(i.key, 1);
  return { have, bad: new Set(items.filter((i) => i.action === "person").map((i) => i.key)) };
}

/** After a run: drops what is in, and gives the rest the code they came back with, so the same rules sort them again. */
export function after(state: State, items: Item[], r: Result): State {
  const byKey = new Map(items.map((i) => [i.key, i])), rows: Row[] = [], closed = [...state.closed];
  for (const [key, outcome] of r.outcome) {
    const item = byKey.get(key)!;
    if (outcome === "in" || outcome === "exists" || item.action === "done") { closed.push(key); continue; }
    const { action: _a, group: _g, reason: _r, attempts: _n, signIn: _s, needs: _w, ...row } = item;
    const code = r.code.get(key);
    if (code) rows.push({ ...row, code, status: 0, message: code === "READ_TIMEOUT" ? "The line was cut while this call was open." : row.message });
    else if (item.action === "send") rows.push({ ...row, code: item.signIn && r.stopped === "signin" ? "INVALID_LOGIN" : "NOT_SENT", status: 0, message: "Not sent before the run stopped." });
    else rows.push(row);
  }
  const saved = state.saved && [...r.ledger.have].flatMap(([k, n]) => Array.from({ length: n }, () => k));
  const lost = new Set(rows.filter((x) => x.code === "READ_TIMEOUT").map((x) => x.key));
  // A call that lost its answer in this run has to be asked for again. Ten minutes pass first, because it may still be at work.
  return { rows, saved, closed, found: state.found.filter((k) => byKey.has(k) && !closed.includes(k)), asked: state.asked.filter((k) => !lost.has(k) || r.outcome.get(k) !== "unknown"), start: (Math.ceil((r.end + (r.stopped === "cut" ? 600 : 0)) / 60) * 60) % 86400 };
}

const SETTLE = 10;   // a run starts with an empty account, so its first seconds are not drawn after a pause
const PAUSE = 60;
export const ROUNDS = 40;
/** A bulk resubmit, pressed again a minute after each run for all that failed, until a run brings nothing more in. */
export function bulk(items: Item[], setup: Setup, ledger: Ledger): Result & { rounds: number } {
  let left = items, start = setup.start, total: Result | null = null, rounds = 0;
  const counts = (i: Item) => i.record === setup.first && i.needs !== "person";
  const wanted = items.filter(counts).length;
  let got = 0, firstDone: number | null = null;
  while (left.length && rounds < ROUNDS) {
    const r = run(left, { ...setup, start }, total?.ledger ?? ledger, "all");
    rounds++;
    const good = left.filter((i) => r.outcome.get(i.key) !== "failed");
    got += good.filter(counts).length;
    if (wanted && got === wanted && firstDone === null) firstDone = r.firstDone;
    if (!total) total = r;
    else {
      for (const [k, o] of r.outcome) { total.outcome.set(k, o); const c = r.code.get(k); if (c) total.code.set(k, c); else total.code.delete(k); }
      total.calls += r.calls; total.refused += r.refused; total.ledger = r.ledger; total.end = r.end;
      for (const [n, x] of Object.entries(r.othersRefused)) total.othersRefused[n] += x;
      total.load = [...total.load, ...r.load.filter((l) => l.t >= start + SETTLE)];
    }
    total.load = [...total.load, { t: r.end, ours: 0, others: Math.min(setup.limit, othersAt(setup.others, r.end)) }];
    if (!good.length) break;
    left = left.filter((i) => r.outcome.get(i.key) === "failed"); start = r.end + PAUSE;
  }
  return { ...(total ?? run([], setup, ledger, "all")), firstDone, rounds };
}

export type Summary = { twice: number; twiceAmount: number; in: number; failed: number; refused: number; othersRefused: number; end: number; firstDone: number | null; calls: number; unknown: number; waiting: number };
export function summary(items: Item[], r: Result): Summary {
  const twiceAmount = items.reduce((n, i) => n + (r.outcome.get(i.key) === "twice" ? i.amount : 0), 0);
  return { twice: count(r, "twice"), twiceAmount, in: count(r, "in"), failed: count(r, "failed"), refused: r.refused,
    othersRefused: Object.values(r.othersRefused).reduce((a, b) => a + b, 0), end: r.end, firstDone: r.firstDone, calls: r.calls,
    unknown: count(r, "unknown"), waiting: items.filter((i) => i.action === "send" && r.outcome.get(i.key) === "waiting").length };
}

/** A cut-off more than twelve hours before the start is meant for the next day. */
const cutoffFor = (cutoff: number, start: number) => (start - cutoff > 12 * 3600 ? cutoff + 86400 : cutoff);
export function compare(state: State, setup: Setup, mishap: Mishap = "none") {
  const items = triage(state.rows, new Set(state.found), new Set(state.asked)), at = { ...setup, start: state.start, cutoff: cutoffFor(setup.cutoff, state.start) }, ledger = ledgerFor(state, items);
  return { items, ledger, at, plan: run(items, at, ledger, "plan", mishap), all: bulk(items, at, ledger) };
}

const cell = (s: string | number) => (/[",\n]/.test(String(s)) ? `"${String(s).replaceAll('"', '""')}"` : String(s));
/** The list a person or a flow works through: order, lane, planned second, instance and key. */
export function rerunCsv(items: Item[], setup: Setup): string {
  const byKey = new Map(items.map((i) => [i.key, i]));
  const none: Ledger = { have: new Map(items.filter((i) => i.action === "done").map((i) => [i.key, 1])), bad: new Set() };
  const planned = run(items, setup, none, "plan", "none", true);
  return ["order,lane,start_after_seconds,instance,record,key,parent",
    ...planned.started.map((s, n) => { const i = byKey.get(s.key)!; return [n + 1, s.lane + 1, Math.round(s.t - setup.start), i.instance, i.record, i.key, i.parent].map(cell).join(","); })].join("\n") + "\n";
}
