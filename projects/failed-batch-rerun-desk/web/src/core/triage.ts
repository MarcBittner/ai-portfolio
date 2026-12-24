import { cells } from "./read";
import { seconds } from "./time";
import type { Action, Item, Row } from "./types";

type Cause = "busy" | "unknown" | "exists" | "changed" | "parent" | "signin" | "data" | "strange" | "unsent";
export const GROUPS: Record<string, { title: string; means: string; does: string; action: Action }> = {
  busy: { title: "Refused, too many calls at once", means: "NetSuite turned the call away before it did any work.", does: "Send again, inside the free slots.", action: "send" },
  signin: { title: "Sign-in refused", means: "The token was not accepted. The records themselves are fine.", does: "Send one test call first. If it is refused too, stop.", action: "send" },
  changed: { title: "Two calls changed the same record", means: "Two calls for one order or invoice ran side by side, and one lost.", does: "Send again, one at a time for each order or invoice.", action: "send" },
  after: { title: "Parent was not there yet", means: "The record points to one that failed in the same batch.", does: "Send after its parent.", action: "send" },
  unsent: { title: "Not sent before the run stopped", means: "Their turn had not come.", does: "Send when the run goes on.", action: "send" },
  lookup: { title: "Timed out, so nobody knows", means: "NetSuite may have saved the record and only the answer was lost.", does: "Look it up in NetSuite before anything is sent.", action: "lookup" },
  missing: { title: "Looked up, and not there", means: "The call timed out before NetSuite saved anything.", does: "Send again.", action: "send" },
  done: { title: "Already in NetSuite", means: "The record is there. Only the answer was lost, or it was sent twice.", does: "Send nothing. Close the failed instance.", action: "done" },
  data: { title: "Bad data", means: "NetSuite read the record and refused what is in it. It will refuse it again.", does: "A person corrects the record at the source.", action: "person" },
  orphan: { title: "Parent is not in this batch", means: "The record points to one that NetSuite does not have and this batch does not bring.", does: "A person finds the missing parent.", action: "person" },
  strange: { title: "No rule for this case", means: "The desk does not know this code, or cannot look up this kind of record.", does: "A person reads the message.", action: "person" },
  held: { title: "Waits for its parent", means: "The parent needs a lookup or a person first.", does: "Held back until the parent is in.", action: "held" },
};
export const ORDER = ["lookup", "busy", "signin", "changed", "after", "unsent", "missing", "done", "data", "orphan", "strange", "held"];

const CODES: Record<string, Cause> = {
  CONCURRENCY_LIMIT_EXCEEDED: "busy", SSS_REQUEST_LIMIT_EXCEEDED: "busy", WS_CONCUR_SESSION_DISALLWD: "busy", WS_REQUEST_BLOCKED: "busy",
  RCRD_HAS_BEEN_CHANGED: "changed", DUP_RCRD: "exists", INVALID_KEY_OR_REF: "parent",
  INVALID_LOGIN: "signin", INVALID_LOGIN_ATTEMPT: "signin", INVALID_LOGIN_CREDENTIALS: "signin", USER_ERROR: "data", INVALID_FLD_VALUE: "data",
  SSS_MISSING_REQD_ARGUMENT: "data", READ_TIMEOUT: "unknown", UNEXPECTED_ERROR: "unknown", SSS_TIME_LIMIT_EXCEEDED: "unknown",
  SSS_USAGE_LIMIT_EXCEEDED: "unknown", NOT_SENT: "unsent",
};

export function cause(r: Pick<Row, "code" | "status" | "message">): Cause {
  if (Object.hasOwn(CODES, r.code)) return CODES[r.code];
  if (/timed? ?out|connection reset/i.test(r.message) || r.status === 408 || r.status >= 500) return "unknown";
  if (r.status === 429) return "busy";
  return r.status === 401 ? "signin" : "strange";
}

/** Folds the attempts of one record into one line. A lost answer stays open, whatever a later attempt said. */
function fold(rows: Row[]) {
  const byKey = new Map<string, Row[]>();
  for (const r of rows) byKey.set(r.key, [...(byKey.get(r.key) ?? []), r]);
  return [...byKey.values()].map((tries) => {
    const sorted = tries.map((r, i) => ({ r, i })).sort((a, b) => (seconds(a.r.time) ?? 0) - (seconds(b.r.time) ?? 0) || a.i - b.i).map((x) => x.r);
    const pick = (c: Cause) => sorted.findLast((r) => cause(r) === c);
    const row = pick("exists") ?? pick("unknown") ?? sorted[sorted.length - 1];
    return { row: { ...row, keySent: sorted.every((r) => r.keySent) }, attempts: sorted.length, signIn: sorted.some((r) => cause(r) === "signin") };
  });
}

/** `found`: keys a lookup saw in NetSuite. `asked`: keys the lookup asked for. */
export function triage(rows: Row[], found: ReadonlySet<string> = new Set(), asked: ReadonlySet<string> = new Set()): Item[] {
  const items = new Map<string, Item>();
  const folded = fold(rows);
  const failed = new Map(folded.map((f) => [f.row.key, f.row]));
  for (const { row, attempts, signIn } of folded) {
    const c = cause(row);
    const group = found.has(row.key) || c === "exists" ? "done"
      : c === "unknown" && !canLookUp(row.record) ? "strange"
      : c === "unknown" ? (asked.has(row.key) ? "missing" : "lookup")
      : c === "parent" ? (failed.has(row.parent) ? "after" : "orphan") : c;
    const reason = c === "unknown" && attempts > 1 && group === "lookup" ? "An earlier try timed out, so a later refusal proves nothing."
      : c === "unknown" && group === "strange" ? `The call got no answer, and the desk has no query for ${row.record}. Look it up by hand.` : "";
    items.set(row.key, { ...row, attempts, signIn, group, action: GROUPS[group].action, reason, needs: GROUPS[group].action === "person" ? "person" : GROUPS[group].action === "lookup" ? "lookup" : "" });
  }
  for (const item of items.values()) {
    if (item.action !== "send") continue;
    const seen = new Set([item.key]);
    for (let up = items.get(item.parent); up; up = items.get(up.parent)) {
      if (seen.has(up.key)) { Object.assign(item, { group: "strange", action: "person", needs: "person", reason: "Its parents point at each other in a circle." }); break; }
      seen.add(up.key);
      if (up.action === "done") break;
      if (up.action === "person" || up.action === "lookup") {
        Object.assign(item, { group: "held", action: "held", needs: up.action, reason: `${up.key} ${up.action === "person" ? "needs a person" : "must be looked up"} first.` });
        break;
      }
    }
  }
  return [...items.values()];
}

/** Records that a plain resubmit could book twice: the answer was lost, and the flow sends no external ID NetSuite could refuse. */
export const atRisk = (items: Item[]) => items.filter((i) => i.group === "lookup" && !i.keySent);

const TYPE: Record<string, string> = { salesorder: "SalesOrd", itemfulfillment: "ItemShip", invoice: "CustInvc", customerpayment: "CustPymt" };
const canLookUp = (record: string) => record === "customer" || Object.hasOwn(TYPE, record);
const quote = (s: string) => `'${s.replaceAll("'", "''")}'`;

/** The SuiteQL that asks for all open records, at most 500 keys a statement. */
export function lookupSql(items: Item[]): string[] {
  const out: string[] = [];
  const groups = new Map<string, string[]>();
  for (const i of items.filter((x) => x.action === "lookup")) {
    const by = `${TYPE[i.record] ?? "customer"}|${i.keySent ? "externalid" : "memo"}`;
    groups.set(by, [...(groups.get(by) ?? []), i.key]);
  }
  for (const [by, keys] of groups) {
    const [type, column] = by.split("|");
    for (let n = 0; n < keys.length; n += 500) {
      const list = keys.slice(n, n + 500).map(quote).join(", ");
      const field = type === "customer" && column === "memo" ? "entityid" : column;
      out.push(type === "customer" ? `SELECT id, ${field} FROM customer WHERE ${field} IN (${list})`
        : `SELECT id, ${field} FROM transaction WHERE type = '${type}' AND ${field} IN (${list})`);
    }
  }
  return out;
}

/** Reads whatever the person pasted from the query result: each cell or word that is one of the keys asked for counts as found. */
export function foundIn(text: string, items: Item[]): Set<string> {
  const words = new Set(text.split(/[\n\r\t,;|]+/).flatMap((w) => [w.trim().replace(/^"|"$/g, ""), ...w.trim().split(/\s+/)]));
  for (const cell of text.split(/[\n\r\t]+/)) words.add(cell.trim());
  try { for (const row of cells(text)) for (const cell of row.cells) words.add(cell); } catch { /* not CSV: the words are enough */ }
  return new Set(items.filter((i) => i.action === "lookup" && words.has(i.key)).map((i) => i.key));
}
