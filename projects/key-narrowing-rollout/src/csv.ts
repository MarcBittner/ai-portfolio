import { sureOf, type Confidence } from "./confidence.ts";
import { grantsOf, propose, type Line, type UsageRow } from "./evidence.ts";
import type { Grant, Pair, Universe } from "./grants.ts";
import type { Offer } from "./propose.ts";

export const COLUMNS = ["time", "action", "resource type", "resource id", "actor type", "key id", "graph id"] as const;
export type Column = (typeof COLUMNS)[number];
export type Mapping = Partial<Record<Column, string>>;
const REQUIRED: Column[] = ["time", "action", "resource id", "key id"];
const OTHER_NAMES: Record<Column, string[]> = {
  "time": ["timestamp", "created at", "date", "occurred at", "at"],
  "action": ["event", "event type", "operation", "event name"],
  "resource type": ["target type", "object type", "type"],
  "resource id": ["resource", "target id", "target", "object id"],
  "actor type": ["actor kind", "principal type"],
  "key id": ["actor id", "api key id", "api key", "key", "actor", "principal id"],
  "graph id": ["graph", "project id", "service id"],
};
const DAY = 86_400_000;
/** Map.groupBy, which Node 20 does not have. This file also runs on the reader's own machine. */
function groupBy<T>(list: T[], key: (x: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const x of list) { const k = key(x), g = groups.get(k); if (g) g.push(x); else groups.set(k, [x]); }
  return groups;
}
export const MAX_BYTES = 5 * 1024 * 1024;

export class CsvError extends Error {}

/** RFC 4180: quotes, doubled quotes, line breaks inside quotes. */
export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  const first = text.slice(0, text.search(/\r?\n|$/)), sep = !first.includes(",") && first.includes(";") ? ";" : !first.includes(",") && first.includes("\t") ? "\t" : ",";
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!;
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
    } else if (ch === '"' && cell === "") quoted = true;
    else if (ch === sep) { row.push(cell); cell = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); cell = "";
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
    } else cell += ch;
  }
  if (quoted) throw new CsvError("A quote is opened and never closed.");
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

const plain = (s: string) => s.trim().replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().replace(/[\s_.-]+/g, " ");
export function matchColumns(header: string[], given: Mapping = {}): Mapping {
  const out: Mapping = {}, left = new Map(header.map((h) => [plain(h), h]));
  for (const c of COLUMNS) {
    if (given[c] && header.includes(given[c]!)) { out[c] = given[c]; continue; }
    const hit = [c, ...OTHER_NAMES[c]].find((n) => left.has(n) && !Object.values(out).includes(left.get(n)!));
    if (hit) out[c] = left.get(hit)!;
  }
  return out;
}

export interface ExportKey { key: string; calls: number; lastUsed: string; grants: Line[]; once: { pair: Pair; at: string }[]; rare: { pair: Pair; why: string }[]; offers: Offer[]; search: "exact" | "greedy" }
export interface ExportReport {
  columns: string[]; mapping: Mapping; missing: Column[]; rows: number; skipped: { reason: string; rows: number }[]; from: string; to: string; days: number;
  keys: ExportKey[]; unused: { key: string; why: string }[]; noReads: boolean; notes: string[];
}
const READ = /(^|[._ -])(read|get|list|view|export|query|download|fetch)/i;
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);

export function analyseExport(text: string, given: Mapping = {}, allKeys: string[] = []): ExportReport {
  const [header, ...body] = parseCsv(text);
  if (!header) throw new CsvError("The file is empty.");
  const mapping = matchColumns(header, given), missing = REQUIRED.filter((c) => !mapping[c]);
  const report: ExportReport = { columns: header, mapping, missing, rows: body.length, skipped: [], from: "", to: "", days: 0, keys: [], unused: [], noReads: false, notes: [] };
  if (missing.length) return report;

  const at = Object.fromEntries(COLUMNS.map((c) => [c, mapping[c] ? header.indexOf(mapping[c]!) : -1])) as Record<Column, number>;
  const skip = new Map<string, number>(), leave = (why: string) => skip.set(why, (skip.get(why) ?? 0) + 1);
  const rows: UsageRow[] = [], universe: Record<string, Set<string>> = {}, typeOf: Record<string, string> = {}, seenByType: Record<string, Set<string>> = {}, made = new Map<string, string>();
  for (const r of body) {
    const get = (c: Column) => (at[c] < 0 ? "" : (r[at[c]] ?? "").trim());
    const raw = get("time"), n = Number(raw), time = raw && Number.isFinite(n) ? (n < 1e11 ? n * 1000 : n) : Date.parse(raw);
    const action = get("action"), key = get("key id"), actor = get("actor type"), graph = get("graph id"), type = get("resource type").toLowerCase();
    if (!Number.isFinite(time) || Math.abs(time) > 8.64e15) { leave("no readable time"); continue; }
    if (!action) { leave("no action"); continue; }
    if (actor && !/key|token|service|machine/i.test(actor)) { leave("done by a person, not a key"); continue; }
    if (!key) { leave("no key id"); continue; }
    const own = get("resource id") || type || "organisation";
    const resource = graph && own !== "org" && own !== graph && !own.startsWith(`${graph}/`) ? `${graph}/${own}` : own;
    if (/key/i.test(type) && /creat/i.test(action)) made.set(get("resource id"), iso(time));
    typeOf[action] = type; (seenByType[type] ??= new Set()).add(resource); universe[action] ??= new Set();
    const pair: Pair = [action, resource];
    rows.push({ key, agent: "", hour: time, calls: 1, shape: { id: pair.join(" "), operation: action, kind: "mutation", document: "", pairs: [pair] } });
  }
  report.skipped = [...skip].map(([reason, n]) => ({ reason, rows: n }));
  if (!rows.length) { report.notes.push("No row was done by a key."); return report; }

  let min = Infinity, max = -Infinity;
  for (const r of rows) { min = Math.min(min, r.hour); max = Math.max(max, r.hour); }
  const window = { start: Math.floor(min / DAY) * DAY, end: (Math.floor(max / DAY) + 1) * DAY };
  report.days = (window.end - window.start) / DAY; report.from = iso(window.start); report.to = iso(window.end - 1);
  // The file cannot say what exists. Everything of the same type it names is the best there is.
  const known: Universe = Object.fromEntries(Object.keys(universe).map((a) => [a, [...(seenByType[typeOf[a]!] ?? [])]]));

  const byKey = groupBy(rows, (r) => r.key);
  for (const [key, mine] of [...byKey].sort(([a], [b]) => a.localeCompare(b))) {
    const p = propose(mine, known, { ...window, namesOnly: true }), last = mine.reduce((m, r) => Math.max(m, r.hour), 0);
    const pairs = groupBy(mine, (r) => r.shape.id), once: ExportKey["once"] = [], rare: ExportKey["rare"] = [];
    const offered = (x: Pair) => p.offers.some((o) => o.grant.action === x[0] && x[1].startsWith(o.grant.resources[0]!));
    for (const list of pairs.values()) {
      const pair = list[0]!.shape.pairs[0]!, c: Confidence = sureOf(list.map((r) => Math.floor((r.hour - window.start) / DAY)), list.length, window);
      if (offered(pair)) continue;
      if (c.level === "once") once.push({ pair, at: iso(list[0]!.hour) }); else if (c.level === "rare") rare.push({ pair, why: c.why });
    }
    report.keys.push({ key, calls: mine.length, lastUsed: iso(last), grants: p.lines, once, rare, offers: p.offers, search: p.search });
    if (report.days >= 45 && last < window.end - 30 * DAY) report.unused.push({ key, why: `Last used ${iso(last)}, more than 30 days before the end of the file.` });
  }
  for (const k of new Set(allKeys.map((x) => x.trim()).filter(Boolean))) if (!byKey.has(k)) report.unused.push({ key: k, why: "On your list of keys, never in the file." });
  for (const [k, day] of made) if (k && !byKey.has(k) && !allKeys.includes(k)) report.unused.push({ key: k, why: `Made on ${day}, never used in the file.` });

  report.noReads = !rows.some((r) => READ.test(r.shape.operation));
  if (report.noReads) report.notes.push("This file has changes only, no reads. A key that also reads would lose that. Watch live calls before you switch anything.");
  if (report.days < 90) report.notes.push(`The file covers ${report.days} days. A job that runs every quarter may not be in it.`);
  report.notes.push("The file cannot say what else exists, so only names that were used are proposed, never everything.");
  if (!allKeys.length) report.notes.push("A key that did nothing is not in an audit export. Add your list of key ids to find those.");
  return report;
}

export const titleOf = (r: ExportReport) => (r.keys.length ? `${r.keys.length} ${r.keys.length === 1 ? "key" : "keys"}, ${r.from} to ${r.to}` : "No key in this file");

export interface GrantsFile { madeFrom: { from: string; to: string; days: number; rows: number }; warnings: string[]; keys: Record<string, { grant: Grant[]; askTheOwner: string[]; search: string }>; revoke: string[] }
export function grantsFile(r: ExportReport): GrantsFile {
  return {
    madeFrom: { from: r.from, to: r.to, days: r.days, rows: r.rows }, warnings: r.notes,
    keys: Object.fromEntries(r.keys.map((k) => [k.key, {
      grant: grantsOf(k.grants), search: k.search,
      askTheOwner: [...k.once.map((o) => `${o.pair.join(" ")}: seen on one day, ${o.at}`), ...k.rare.map((o) => `${o.pair.join(" ")}: ${o.why}`),
        ...k.offers.map((o) => `${o.grant.action}: ${o.covers} names start with ${o.grant.resources[0]}. A list will be out of date with the next one.`)],
    }])),
    revoke: r.unused.map((u) => u.key),
  };
}
