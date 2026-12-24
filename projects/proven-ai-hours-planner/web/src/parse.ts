import type { Claim, Connector, Row } from "./types";

export const MAX_ROWS = 20_000;
/** Weeks are subtracted from each other, so calendar codes such as 202601 would give wrong gaps. */
export const MAX_WEEK = 520;
export const MAX_CHARS = 2_000_000;
const MAX_ERRORS = 8;

export const LOG_COLUMNS = ["task", "person", "week", "items", "minutes", "returned", "ai_items"];
export const CLAIM_COLUMNS = ["task", "team", "claim", "hours", "start_week", "connector"];

export interface Parsed<T> { rows: T[]; errors: string[] }

function cells(text: string, delimiter: string): { line: number; cells: string[] }[] {
  const out: { line: number; cells: string[] }[] = [];
  let [row, cell, quoted, line, startLine] = [[] as string[], "", false, 1, 1];
  const endRow = () => {
    row.push(cell);
    if (row.some((c) => c.trim())) out.push({ line: startLine, cells: row.map((c) => c.trim()) });
    [row, cell] = [[], ""];
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === delimiter) { row.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); startLine = line; }
    else cell += c;
  }
  endRow();
  return out;
}

function table(text: string, columns: string[]): { get: (string[])[]; lines: number[]; errors: string[] } {
  const none = (error: string) => ({ get: [], lines: [], errors: [error] });
  if (text.length > MAX_CHARS) return none("This table is over 2 MB. Paste fewer weeks or fewer tasks.");
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  if (!clean.trim()) return none("The box is empty. Paste a table with a heading row.");
  const head = clean.trimStart().split("\n")[0];
  const delimiter = ["\t", ";", ","].find((d) => head.includes(d)) ?? ",";
  const all = cells(clean, delimiter);
  const names = all[0].cells.map((c) => c.toLowerCase().replace(/[\s-]+/g, "_"));
  const missing = columns.filter((c) => !names.includes(c));
  if (missing.length) return none(`The heading row has no column ${missing.join(", ")}.`);
  const body = all.slice(1);
  if (!body.length) return none("The table has no rows under its heading.");
  if (body.length > MAX_ROWS) return none("The table has more than 20,000 rows. Paste fewer weeks or fewer tasks.");
  const at = columns.map((c) => names.indexOf(c));
  return { get: body.map((r) => at.map((i) => r.cells[i] ?? "")), lines: body.map((r) => r.line), errors: [] };
}

const isNumber = (s: string) => /^\d+(\.\d+)?$/.test(s) && Number(s) <= 1_000_000;
const isWhole = (s: string) => /^\d{1,7}$/.test(s);

function read<T>(text: string, columns: string[], one: (c: string[]) => T | string): Parsed<T> {
  const t = table(text, columns);
  const rows: T[] = [];
  const errors = [...t.errors];
  let more = 0;
  t.get.forEach((c, i) => {
    const r = one(c);
    if (typeof r !== "string") rows.push(r);
    else if (errors.length < MAX_ERRORS) errors.push(`Line ${t.lines[i]}: ${r}`);
    else more++;
  });
  if (more) errors.push(`And ${more} more lines with a problem.`);
  return { rows, errors };
}

export function parseLog(text: string): Parsed<Row> {
  const seen = new Set<string>();
  return read<Row>(text, LOG_COLUMNS, ([task, person, week, items, minutes, returned, ai]) => {
    if (!task || !person) return "task and person must be filled in.";
    if (task.length > 60) return "the task name is longer than 60 characters.";
    if (!isWhole(week) || +week > MAX_WEEK) return `week must count up from 1 to ${MAX_WEEK}, not "${week.slice(0, 20)}".`;
    for (const [name, v] of [["items", items], ["returned", returned], ["ai_items", ai]]) {
      if (!isWhole(v)) return `${name} must be a whole number from 0, not "${v.slice(0, 20)}".`;
    }
    if (!isNumber(minutes)) return `minutes must be a number such as 95 or 95.5, not "${minutes.slice(0, 20)}".`;
    if (Number(returned) > Number(items)) return "more items returned than done.";
    if (Number(ai) > Number(items)) return "more items done with AI than done at all.";
    const key = JSON.stringify([task, person, week]);
    if (seen.has(key)) return `${person.slice(0, 30)} has week ${week} twice for this task.`;
    seen.add(key);
    return { task, person, week: +week, items: +items, minutes: +minutes, returned: +returned, ai: +ai };
  });
}

export function parseClaims(text: string): Parsed<Claim> {
  const first = new Map<string, Claim>();
  return read<Claim>(text, CLAIM_COLUMNS, ([task, team, claim, hours, start, rawConnector]) => {
    const connector = (rawConnector.toLowerCase() || "none") as Connector;
    if (!task || !team || !claim) return "task, team and claim must be filled in.";
    if (Math.max(task.length, team.length, claim.length) > 60) return "a name is longer than 60 characters.";
    if (!isNumber(hours)) return `hours must be a number from 0, not "${hours.slice(0, 20)}".`;
    if (!isWhole(start)) return `start_week must be a whole number, not "${start.slice(0, 20)}".`;
    if (!["approved", "open", "none"].includes(connector)) return "connector must be approved, open or none.";
    const c = { task, team, claim, hours: +hours, start: +start, connector };
    const f = first.get(task);
    if (f && f.start !== c.start) return `this task has start week ${f.start} on an earlier line.`;
    if (f && (f.connector !== connector || f.team !== team)) return "team and connector must match the earlier line of this task.";
    if (!f && first.size >= 40) return "more than 40 different tasks.";
    if (!f) first.set(task, c);
    return c;
  });
}

export function crossCheck(claims: Claim[], rows: Row[]): string[] {
  const [a, b] = [new Set(claims.map((c) => c.task)), new Set(rows.map((r) => r.task))];
  return [
    ...[...a].filter((t) => !b.has(t)).map((t) => `"${t}" has a claim but no line in the work log.`),
    ...[...b].filter((t) => !a.has(t)).map((t) => `"${t}" is in the work log but has no claim.`),
  ].slice(0, MAX_ERRORS);
}

function cell(v: string | number): string {
  if (typeof v === "number") return String(v);
  const safe = /^[=+\-@]/.test(v) ? `'${v}` : v;
  return /[",;\t\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}
const csv = (head: string[], rows: (string | number)[][]) => [head, ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";

export const toCsv = (rows: Row[]) =>
  csv(LOG_COLUMNS, rows.map((r) => [r.task, r.person, r.week, r.items, r.minutes, r.returned, r.ai]));
export const claimsToCsv = (claims: Claim[]) =>
  csv(CLAIM_COLUMNS, claims.map((c) => [c.task, c.team, c.claim, c.hours, c.start, c.connector]));
