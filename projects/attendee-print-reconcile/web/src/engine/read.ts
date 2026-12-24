import { fixCase, norm, parseName, repairAccents, when } from "./text";
import type { Badge, ClientRow, FileKind, Mapping, Reg, Table } from "./types";

export interface Column {
  id: string;
  label: string;
  headings: string[];
}
const col = (id: string, label: string, ...headings: string[]): Column => ({ id, label, headings: [label.toLowerCase(), ...headings] });

const conf = col("conf", "Confirmation #", "confirmation", "confirmation number", "conf", "confirmation no", "registration id", "reference");
const title = col("title", "Title", "job title", "position");
const company = col("company", "Company", "company name", "organization", "organisation", "firm");
const email = col("email", "Email", "email address", "e mail", "work email");
const first = col("first", "First name", "first", "given name");
const last = col("last", "Last name", "last", "surname", "family name");
const name = col("name", "Name", "full name", "attendee", "attendee name", "name on badge", "badge name", "guest");

export const COLUMNS: Record<FileKind, Column[]> = {
  registration: [
    conf, first, last, col("shown", "Badge name", "preferred name", "nickname", "name on badge"), title, company, email,
    col("type", "Registration type", "attendee type", "badge type", "type"),
    col("status", "Status", "registration status", "response"),
    col("registered", "Registered", "registration date", "registered on", "created", "created date", "original response date"),
    col("changed", "Last modified", "modified", "last modified date", "cancelled on", "cancellation date", "updated"),
  ],
  client: [name, first, last, title, company, email, col("role", "Role", "type", "badge type", "category")],
  printed: [col("no", "Badge no.", "badge no", "badge number", "no"), conf, name, title, company, col("type", "Badge type", "registration type", "type"), email],
};

export const FILE_LABEL: Record<FileKind, string> = { registration: "Registration export", client: "Client's list", printed: "Print file" };

interface Rows {
  registration: Reg[];
  client: ClientRow[];
  printed: Badge[];
}

export interface FileRead<K extends FileKind> {
  rows: Rows[K];
  /** Sheet row numbers that hold something but no name. */
  unreadable: number[];
  problem: string;
  headings: string[];
  mapping: Mapping;
}

/** CSV, or the tab-separated rows a spreadsheet puts on the clipboard. */
export function parseText(text: string): Table {
  const s = text.replace(/^\uFEFF/, "");
  const firstLine = s.split(/\r?\n/).find((l) => l.trim()) ?? "";
  const sep = firstLine.includes("\t") ? "\t" : (firstLine.match(/;/g)?.length ?? 0) > (firstLine.match(/,/g)?.length ?? 0) ? ";" : ",";
  const out: Table = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      if (c !== '"') cell += c;
      else if (s[i + 1] === '"') (cell += '"'), i++;
      else quoted = false;
    } else if (c === '"' && cell === "") quoted = true;
    else if (c === sep) row.push(cell.trim()), (cell = "");
    else if (c === "\n") row.push(cell.trim()), out.push(row), (row = []), (cell = "");
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) row.push(cell.trim()), out.push(row);
  return out;
}

export const toText = (t: Table): string =>
  t.map((r) => r.map((c) => (/[",\n\t;]/.test(c) ? `"${c.replace(/"/g, '""')}"` : c)).join(",")).join("\n");

function findColumns(kind: FileKind, table: Table, chosen: Mapping): { at: number; mapping: Mapping } {
  let best = { at: 0, mapping: {} as Mapping }, most = -1;
  table.slice(0, 15).forEach((cells, at) => {
    const heads = cells.map(norm), mapping: Mapping = {}, used = new Set<number>();
    for (const c of COLUMNS[kind]) {
      for (const h of c.headings) {
        const i = heads.findIndex((x, n) => x === norm(h) && !used.has(n));
        if (i >= 0) {
          mapping[c.id] = i;
          used.add(i);
          break;
        }
      }
    }
    const n = Object.keys(mapping).length;
    if (n > most) (most = n), (best = { at, mapping });
  });
  const mapping = { ...best.mapping, ...chosen };
  for (const k of Object.keys(mapping)) if (mapping[k] < 0) delete mapping[k];
  return { at: best.at, mapping };
}

function stateOf(status: string): Reg["state"] {
  const s = norm(status);
  if (/^(accepted|confirmed|registered|attending|active|yes|complete|completed|approved|new)$/.test(s)) return "live";
  if (/^(cancelled|canceled|declined|no|not attending|deleted|no longer attending|denied)$/.test(s)) return "out";
  if (/^(waitlisted|waitlist|on waitlist|pending|pending approval|invited|no response)$/.test(s)) return "wait";
  return "unknown";
}

function clean(raw: string): string {
  return repairAccents(raw.replace(/[\u00a0\u200b]/g, " ").replace(/\s+/g, " ").trim());
}

export function readFile<K extends FileKind>(kind: K, table: Table, chosen: Mapping = {}): FileRead<K> {
  const { at, mapping } = findColumns(kind, table, chosen);
  const headings = table[at] ?? [];
  const has = (id: string) => mapping[id] !== undefined;
  const label = (id: string) => COLUMNS[kind].find((c) => c.id === id)!.label;
  const missing: string[] = [];
  if (!has("last") && !has("name")) missing.push(kind === "registration" ? "First name and Last name" : "Name");
  if (kind === "registration" && !has("status")) missing.push(label("status"));
  const base = { rows: [] as unknown as Rows[K], unreadable: [] as number[], headings, mapping };
  if (!table.some((r) => r.some(Boolean))) return { ...base, problem: "This file is empty." };
  if (missing.length)
    return { ...base, problem: `No column for ${missing.join(" or ")}. Headings found in row ${at + 1}: ${headings.filter(Boolean).join(", ") || "none"}. Choose the column below.` };

  const rows: unknown[] = [];
  table.slice(at + 1).forEach((cells, i) => {
    const row = at + 2 + i;
    if (!cells.some((c) => c.trim())) return;
    const raw = (id: string) => (has(id) ? (cells[mapping[id]] ?? "").replace(/\s+/g, " ").trim() : "");
    const get = (id: string) => clean(raw(id));
    const whole = parseName(get("name"));
    const f = get("first") || whole.first, l = get("last") || whole.last;
    if (!l && !f) return void base.unreadable.push(row);
    const names = { first: fixCase(f, true), last: fixCase(l) };
    if (kind === "printed") {
      rows.push({ row, no: raw("no") || `row ${row}`, conf: raw("conf"), name: raw("name"), title: raw("title"), company: raw("company"), type: raw("type"), email: raw("email") });
    } else if (kind === "client") {
      const id = norm(`${names.first} ${names.last} ${get("company")} ${get("email")}`);
      rows.push({ row, id, ...names, title: get("title"), company: get("company"), email: get("email"), role: get("role") });
    } else {
      const repairs: string[] = [];
      if (raw("first") + raw("last") !== get("first") + get("last")) repairs.push("Broken accents repaired");
      if (f !== names.first || l !== names.last) repairs.push("Capitals corrected");
      rows.push({
        row, id: "", conf: raw("conf"), ...names, shown: fixCase(get("shown"), true), title: get("title"), company: get("company"), email: get("email"),
        type: get("type") || "Attendee", status: raw("status"), state: stateOf(raw("status")), registered: when(raw("registered")), changed: when(raw("changed")), repairs,
      });
    }
  });
  if (kind === "registration") {
    const regs = rows as Reg[], uses = new Map<string, number>();
    for (const r of regs) uses.set(r.conf, (uses.get(r.conf) ?? 0) + 1);
    // One number can cover several rows: a guest of the registrant, or one row per session.
    for (const r of regs) r.id = r.conf && uses.get(r.conf) === 1 ? r.conf : norm(`${r.conf} ${r.first} ${r.last}`) + (r.conf ? "" : "~" + norm(`${r.email} ${r.company} ${r.title}`));
  }
  const problem = rows.length || kind !== "registration" ? "" : "This file has headings but no people under them.";
  return { ...base, rows: rows as Rows[K], problem };
}
