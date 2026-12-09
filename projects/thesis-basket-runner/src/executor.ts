import { createHash } from "node:crypto";
import { BrokerTimeout, PaperBroker, ProcessCrash, type Order, type Side } from "./broker.ts";

export type Event =
  | { kind: "intent"; runId: string; order: Order }
  | { kind: "submitting"; runId: string; clientOrderId: string; attempt: number }
  | { kind: "unknown"; runId: string; clientOrderId: string; why: string }
  | { kind: "done"; runId: string; clientOrderId: string; status: string; filledMilli: number; via: "reply" | "lookup" };

export interface Journal { events: Event[] }
export interface RunResult { outcome: "complete" | "crashed" | "halted"; submitted: number; log: string[] }

const MAX_ATTEMPTS = 3;

export const clientOrderId = (runId: string, sym: string, side: Side) =>
  `${side}-${sym}-${createHash("sha256").update(`${runId}|${sym}|${side}`).digest("hex").slice(0, 10)}`;

/** Write-ahead: the full order list is journalled once, so a resumed run never recomputes it. */
export function writeIntents(journal: Journal, runId: string, orders: Omit<Order, "clientOrderId">[]): void {
  if (journal.events.some((e) => e.runId === runId)) return;
  for (const o of [...orders].sort((a, b) => (a.side === b.side ? 0 : a.side === "sell" ? -1 : 1))) {
    journal.events.push({ kind: "intent", runId, order: { ...o, clientOrderId: clientOrderId(runId, o.sym, o.side) } });
  }
}

/** Safe to call any number of times for the same runId: all state comes from the journal and the broker. */
export function execute(journal: Journal, broker: PaperBroker, runId: string): RunResult {
  const log: string[] = [];
  let submitted = 0;
  const events = () => journal.events.filter((e) => e.runId === runId);

  for (const e of events()) {
    if (e.kind !== "intent") continue;
    const o = e.order;
    const mine = events().filter((x) => x.kind !== "intent" && x.clientOrderId === o.clientOrderId);
    const tag = `${o.side} ${(o.qtyMilli / 1000).toFixed(3)} ${o.sym}`;
    if (mine.some((x) => x.kind === "done")) { log.push(`${tag}: already settled, nothing sent`); continue; }

    let attempt = mine.filter((x) => x.kind === "submitting").length;
    let tries = 0;
    for (;;) {
      if (attempt > 0) {
        // An earlier attempt exists whose outcome we do not know. Ask before sending again.
        try {
          const found = broker.lookup(o.clientOrderId);
          if (found) {
            journal.events.push({ kind: "done", runId, clientOrderId: o.clientOrderId, status: found.status, filledMilli: found.filledMilli, via: "lookup" });
            log.push(`${tag}: broker already has it (${found.status}), adopted, not resent`);
            break;
          }
          log.push(`${tag}: broker has no such order, safe to send`);
        } catch (err) {
          log.push(`${tag}: cannot confirm (${(err as Error).message}). HALT: unknown is not the same as failed`);
          return { outcome: "halted", submitted, log };
        }
      }
      if (tries === MAX_ATTEMPTS) {
        log.push(`${tag}: ${MAX_ATTEMPTS} attempts used. HALT for a person`);
        return { outcome: "halted", submitted, log };
      }
      attempt++; tries++;
      journal.events.push({ kind: "submitting", runId, clientOrderId: o.clientOrderId, attempt });
      try {
        submitted++;
        const r = broker.submit(o);
        journal.events.push({ kind: "done", runId, clientOrderId: o.clientOrderId, status: r.status, filledMilli: r.filledMilli, via: "reply" });
        log.push(`${tag}: ${r.status}${r.status === "partial" ? ` (${(r.filledMilli / 1000).toFixed(3)} filled; the next check handles the rest)` : ""}`);
        break;
      } catch (err) {
        if (err instanceof ProcessCrash) {
          log.push(`${tag}: ${err.message}. Process gone.`);
          return { outcome: "crashed", submitted, log };
        }
        journal.events.push({ kind: "unknown", runId, clientOrderId: o.clientOrderId, why: (err as Error).message });
        const backoff = 250 * 2 ** (tries - 1);
        log.push(`${tag}: ${err instanceof BrokerTimeout ? "timeout" : "error"}: ${(err as Error).message}; back off ${backoff} ms`);
      }
    }
  }
  return { outcome: "complete", submitted, log };
}

/** The loop most people write first. Kept as the control the eval compares against. */
export function executeNaive(broker: PaperBroker, runId: string, orders: Omit<Order, "clientOrderId">[]): RunResult {
  let submitted = 0;
  for (const o of orders) {
    for (let i = 0; i < MAX_ATTEMPTS; i++) {
      try {
        submitted++;
        broker.submit({ ...o, clientOrderId: clientOrderId(runId, o.sym, o.side) });
        break;
      } catch (err) {
        if (err instanceof ProcessCrash) return { outcome: "crashed", submitted, log: [] };
      }
    }
  }
  return { outcome: "complete", submitted, log: [] };
}

export const duplicates = (broker: PaperBroker) =>
  broker.orders.length - new Set(broker.orders.map((o) => o.clientOrderId)).size;
