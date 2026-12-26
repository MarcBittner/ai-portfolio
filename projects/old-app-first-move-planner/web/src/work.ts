import { conflicts, keyOf, together, type Cut, type Knot } from "./knots";
import type { Endpoint, Tx, Write } from "./log";
import type { Step } from "./plan";

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const listed = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

/** Agents get endpoints that only read, or that change one table on its own. Guarded tables stay with people. */
export function fitForAgent(e: Endpoint, follows: Set<string>, guard: Set<string>): boolean {
  const touched = [...e.reads.map((r) => r.table), ...e.txs.flatMap((t) => t.writes.map((w) => w.table))];
  if (touched.some((t) => guard.has(t))) return false;
  return new Set(e.txs.flatMap((t) => together(e, t, follows).map((w) => w.table))).size <= 1;
}

export function verdict(endpoints: Endpoint[], follows: Set<string>, chosen: Set<string>) {
  const c = conflicts(endpoints, follows, chosen);
  const torn = c.split.reduce((n, x) => n + x.count, 0), second = c.second.reduce((n, x) => n + x.count, 0);
  const empty = !endpoints.some((e) => chosen.has(e.id) && e.txs.length);
  return { ...c, clean: !empty && !torn && !second, empty, torn, tornBy: c.split.length, secondWrites: second, second: c.second.length, secondList: c.second };
}

export type Next = { kind: "untie" | "decide" | "unplanned" | "none" } | { kind: "take"; endpoints: string[] } | { kind: "order"; step: number };

/** What the main button does next for the move on the table. */
export function nextMove(v: ReturnType<typeof verdict>, waiting: number, options: Cut[], groups: Knot[], steps: Step[], chosen: string[]): Next {
  if (waiting) return { kind: "untie" };
  const mine = groups.filter((g) => g.tables.some((t) => v.tables.includes(t)));
  if (v.torn && options.some((c) => mine.some((g) => g.tables.includes(c.table)))) return { kind: "decide" };
  if (v.torn || v.second) return { kind: "take", endpoints: [...new Set(mine.flatMap((g) => g.endpoints))].filter((e) => !chosen.includes(e)).sort() };
  if (v.empty) return { kind: "none" };
  const step = steps.findIndex((s) => mine.includes(s.knot));
  return step < 0 ? { kind: "unplanned" } : { kind: "order", step };
}

const what = (w: Write) => `${w.ops.join(" and ")} ${w.table}${w.cols.length ? ` (${w.cols.join(", ")})` : ""}`;

/** The task as a contractor, an engineer or a coding agent gets it. */
export function workOrder(endpoints: Endpoint[], follows: Set<string>, guard: Set<string>, step: Step, number: number, decided: Set<string>): string {
  const byId = new Map(endpoints.map((e) => [e.id, e]));
  const out = [`STEP ${number}: MOVE ${step.knot.tables.join(", ").toUpperCase()}`,
    `Weeks ${week(step.start)} to ${week(step.built)}, then watched until week ${week(step.done)}. ${plural(Math.round(step.hours), "hour")}, of which ${Math.round(step.own)} in-house.`,
    step.alone ? "In-house engineers only. It would not be finished before the contractors hand over." : "Contractors and in-house engineers together. Handed over before the contract ends.",
    "", "THE RULE FOR THIS STEP", `From the switch on, only the new app changes ${listed(step.knot.tables)}. The old app gets no more write access to ${step.knot.tables.length === 1 ? "it" : "them"}.`, "", "ENDPOINTS"];
  for (const id of step.moves) {
    const e = byId.get(id)!;
    out.push("", id, `  Who writes it: ${fitForAgent(e, follows, guard) ? "a coding agent may draft it, an engineer reviews it" : e.txs.length + e.reads.length && touches(e, guard) ? `${step.alone ? "an in-house engineer" : "an in-house engineer, or a contractor with in-house review"}. It touches guarded data` : `${step.alone ? "an in-house engineer" : "an engineer"}. It changes more than one table`}.`);
    for (const tx of e.txs) {
      const kept = together(e, tx, follows), later = tx.writes.filter((w) => !kept.includes(w));
      out.push(`  In one transaction: ${kept.map(what).join(", ")}. Seen ${plural(tx.count, "time")} in the log.`);
      const locked = kept.filter((w) => w.locked).map((w) => w.table);
      if (locked.length) out.push(`  Lock the row in ${listed(locked)} first, as the old app does.`);
      for (const w of later) {
        out.push(`  In the same transaction, store an event for ${w.table}${w.cols.length ? ` (${w.cols.join(", ")})` : ""}. The owner of ${w.table} applies it. Applying it twice must change nothing.`);
        if (decided.has(keyOf(id, w.table))) out.push(`  DECIDED BY YOU: ${w.table} may lag here. A daily check compares both sides and lists each difference.`);
      }
    }
    if (e.reads.length) out.push(`  Reads: ${e.reads.map((r) => r.table + (r.fresh ? " (must be current)" : "")).join(", ")}.`);
    if (e.failed) out.push(`  The old version failed ${plural(e.failed, "time")} in ${plural(e.calls, "call")}. Find out why before copying it.`);
  }
  out.push("", "BETWEEN THE TWO APPS");
  if (!step.bridgeList.length) out.push("  Nothing new is needed.");
  for (const b of step.bridgeList) out.push(`  ${bridge(b)}`);
  out.push("", "DONE WHEN", "  Each request of the log, sent to both apps, gives the same status and the same rows.",
    `  The old app has lost its write access to ${listed(step.knot.tables)}, and nothing failed for a week.`, "  The route can be switched back without losing a row.");
  return out.join("\n") + "\n";
}

const touches = (e: Endpoint, guard: Set<string>) => [...e.reads.map((r) => r.table), ...e.txs.flatMap((t: Tx) => t.writes.map((w) => w.table))].some((t) => guard.has(t));
export const week = (n: number) => String(Math.max(1, Math.ceil(n + 1e-9)));

export function bridge(b: string): string {
  const feed = /^feed (\S+) to (old|new)$/.exec(b), event = /^event (\S+) to (old|new)$/.exec(b);
  if (feed) return `Copy ${feed[1]} to the ${feed[2]} app as it changes. Read-only there.`;
  if (event) return `Send events for ${event[1]} to the ${event[2]} app, which owns ${event[1]}.`;
  const call = /^call from (.+) (?:for|to change) (\S+)$/.exec(b)!;
  return b.includes(" to change ") ? `${call[1]} asks the owner of ${call[2]} to make the change.` : `${call[1]} asks the owner of ${call[2]} each time, because the answer must be current.`;
}
