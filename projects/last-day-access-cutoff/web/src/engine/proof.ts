import { readTable, type Parsed } from "./csv";
import { closesAt } from "./model";
import { parseLocal } from "./time";
import type { Finishes, Way } from "./types";

export interface LogRow { at: number; way: string; event: string; outcome: "ok" | "refused" | "removed" }
export interface Verdict {
  wayId: string;
  state: "closed" | "used-after" | "no-proof" | "still-open";
  usedInWindow: LogRow[];
  /** The line the verdict rests on. */
  row: LogRow | null;
}

export const STATE: Record<Verdict["state"], string> = {
  closed: "Closed, the log agrees", "used-after": "Used after it was closed", "no-proof": "No proof in the log", "still-open": "Still open",
};

const OUTCOMES = ["ok", "refused", "removed"];
const MAX_LINES = 5000;

export function readLog(text: string, leaves: number): Parsed<LogRow> {
  const table = readTable(text, ["time", "way", "outcome"]);
  if (table.errors.length) return { rows: [], errors: table.errors };
  if (!table.rows.length) return { rows: [], errors: ["The log has a header but no lines."] };
  if (table.rows.length > MAX_LINES) return { rows: [], errors: [`The log has ${table.rows.length} lines. The limit is ${MAX_LINES}.`] };
  const rows: LogRow[] = [];
  const errors: string[] = [];
  for (const { line, get } of table.rows) {
    const t = parseLocal(get("time"));
    const outcome = get("outcome").toLowerCase();
    if (t === null) errors.push(`Line ${line}: "${get("time")}" is not a time like 2026-03-06 17:30.`);
    else if (!OUTCOMES.includes(outcome)) errors.push(`Line ${line}: outcome must be ok, refused or removed, not "${outcome}".`);
    else if (!get("way")) errors.push(`Line ${line}: the way is empty.`);
    else rows.push({ at: (t - leaves) / 60000, way: get("way"), event: get("event"), outcome: outcome as LogRow["outcome"] });
  }
  return errors.length ? { rows: [], errors } : { rows: rows.sort((a, b) => a.at - b.at), errors: [] };
}

const sameWay = (w: Way, r: LogRow) => r.way.toLowerCase() === w.name.toLowerCase();

/** A device nobody has seen gets an end once the log says that its sent wipe has reported back. */
export function withReports(ways: Way[], done: Finishes, log: LogRow[]): Way[] {
  return ways.map((w) => {
    if (w.kind !== "device" || w.onlineIn !== null || !(w.id in done)) return w;
    const last = log.filter((r) => r.at > 0 && sameWay(w, r)).pop();
    return last?.outcome === "removed" ? { ...w, onlineIn: last.at } : w;
  });
}

export function checkLog(ways: Way[], finishes: Finishes, forced: string[], log: LogRow[]): { verdicts: Verdict[]; unlisted: LogRow[] } {
  const after = log.filter((r) => r.at > 0);
  const verdicts = ways.map((w): Verdict => {
    const closed = closesAt(w, ways, finishes, forced);
    const mine = after.filter((r) => sameWay(w, r));
    const used = mine.filter((r) => r.outcome === "ok");
    const usedInWindow = used.filter((r) => r.at <= closed);
    const usedAfter = used.filter((r) => r.at > closed);
    const last = mine[mine.length - 1] ?? null;
    if (usedAfter.length) return { wayId: w.id, state: "used-after", usedInWindow, row: usedAfter[usedAfter.length - 1] };
    if (closed === Infinity) return { wayId: w.id, state: "still-open", usedInWindow, row: last };
    // A refusal while the way still counts as open can be a mistyped password.
    const proven = last !== null && (last.outcome === "removed" || (last.outcome === "refused" && last.at >= closed));
    return { wayId: w.id, state: proven ? "closed" : "no-proof", usedInWindow, row: last };
  });
  const names = new Set<string>();
  const unlisted = after.filter((r) => {
    if (r.outcome !== "ok" || ways.some((w) => sameWay(w, r)) || names.has(r.way.toLowerCase())) return false;
    names.add(r.way.toLowerCase());
    return true;
  });
  return { verdicts, unlisted };
}
