import { facing } from "./rules";
import { KINDS, PRIORITIES, USES, type Item, type Kind, type Op, type Priority, type Request, type Use } from "./types";

export interface Parsed<T> { value: T; errors: string[] }
export const MAX_ITEMS = 120;
const MAX_FT = 5000;

const PLAN_COLUMNS = ["Id", "Name", "Kind", "Use", "X", "Y", "Width", "Depth", "Height"];
const REQUEST_COLUMNS = ["Request", "From", "Priority", "Title", "Action", "Item", ...PLAN_COLUMNS.slice(1)];
const SIZES = [["x", "X"], ["y", "Y"], ["w", "Width"], ["d", "Depth"], ["h", "Height"]] as const;

function cells(line: string, sep: string): string[] {
  const out: string[] = [];
  let cell = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c === '"' && line[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell) quoted = true;
    else if (c === sep) { out.push(cell.trim()); cell = ""; }
    else cell += c;
  }
  return [...out, cell.trim()];
}

interface Row { line: number; get: (column: string) => string }

function rows(text: string, need: string[], errors: string[]): Row[] {
  const lines = text.split(/\r\n|\r|\n/).map((t, i) => ({ t, line: i + 1 })).filter((l) => l.t.trim());
  if (!lines.length) { errors.push("The table is empty."); return []; }
  const sep = lines[0].t.includes("\t") ? "\t" : ",";
  const head = cells(lines[0].t, sep).map((h) => h.toLowerCase());
  const missing = need.filter((c) => !head.includes(c.toLowerCase()));
  if (missing.length) { errors.push(`Line ${lines[0].line}: the first line must name the columns. Missing: ${missing.join(", ")}.`); return []; }
  return lines.slice(1).map(({ t, line }) => {
    const c = cells(t, sep);
    return { line, get: (column) => { const i = head.indexOf(column.toLowerCase()); return i < 0 ? "" : c[i] ?? ""; } };
  });
}

function number(row: Row, column: string, errors: string[]): number | undefined {
  const raw = row.get(column).replace(/,/g, "");
  if (!raw) return undefined;
  const n = Number(raw);
  if (!/^-?\d*\.?\d+$/.test(raw) || Math.abs(n) > MAX_FT) { errors.push(`Line ${row.line}: ${column} "${row.get(column)}" is not a number of feet up to ${MAX_FT}.`); return undefined; }
  if (n <= 0 && (column === "Width" || column === "Depth")) { errors.push(`Line ${row.line}: ${column} must be more than 0.`); return undefined; }
  if (n < 0 && column === "Height") { errors.push(`Line ${row.line}: Height cannot be below 0.`); return undefined; }
  return n;
}

const clean = (s: string, max: number) => s.slice(0, max);

function readUse(row: Row, errors: string[]): Use | undefined {
  const use = row.get("Use").toLowerCase();
  if (use && !USES.includes(use as never)) { errors.push(`Line ${row.line}: Use "${use}" is not one of ${USES.join(", ")}.`); return undefined; }
  return use as Use;
}

function readItem(row: Row, id: string, errors: string[]): Item | null {
  const before = errors.length;
  const kind = row.get("Kind").toLowerCase() as Kind;
  if (!id) errors.push(`Line ${row.line}: the item has no id.`);
  if (!KINDS.includes(kind)) errors.push(`Line ${row.line}: Kind "${kind}" is not one of ${KINDS.join(", ")}.`);
  const use = readUse(row, errors);
  if (kind === "tent" && use === "") errors.push(`Line ${row.line}: a tent needs a Use (${USES.join(", ")}), because it sets how many people it holds.`);
  const v: Record<string, number> = {};
  for (const [k, column] of SIZES) {
    const n0 = errors.length;
    const n = number(row, column, errors);
    if (n === undefined && errors.length === n0 && k !== "h") errors.push(`Line ${row.line}: ${column} is empty.`);
    v[k] = n ?? 0;
  }
  if (errors.length > before) return null;
  return { id, name: clean(row.get("Name"), 60) || id, kind, use: use!, x: v.x, y: v.y, w: v.w, d: v.d, h: v.h };
}

export function parsePlan(text: string): Parsed<Item[]> {
  const errors: string[] = [];
  const value: Item[] = [];
  const seen = new Set<string>();
  for (const row of rows(text, ["Id", "Kind", "X", "Y", "Width", "Depth"], errors)) {
    const id = clean(row.get("Id"), 20);
    const i = readItem(row, id, errors);
    if (!i) continue;
    if (seen.has(id)) { errors.push(`Line ${row.line}: the id ${id} is used twice.`); continue; }
    seen.add(id);
    value.push(i);
  }
  if (errors.length) return { value, errors };
  if (value.length > MAX_ITEMS) errors.push(`The plan has ${value.length} items. The desk takes up to ${MAX_ITEMS}.`);
  const fields = value.filter((i) => i.kind === "field");
  if (fields.length !== 1) errors.push(`The plan needs exactly one field. It has ${fields.length}.`);
  else for (const i of value) if ((i.kind === "stand" || i.kind === "wheelchair") && !facing(i, fields[0])) errors.push(`${i.id} must stand clear of one side of the field, or the desk cannot tell which way it looks.`);
  if (value.filter((i) => i.kind === "stand").reduce((s, i) => s + (i.w * i.d) / 5.2, 0) > 100_000) errors.push("The stands hold more than 100,000 seats. The desk stops there.");
  return { value, errors };
}

export function parseRequests(text: string, plan: Item[]): Parsed<Request[]> {
  const errors: string[] = [];
  const found = new Map<string, Request>();
  const onPlan = new Map(plan.map((i) => [i.id, i]));
  const added = new Map<string, string>();
  for (const row of rows(text, ["Request", "Action", "Item"], errors)) {
    const id = clean(row.get("Request"), 20), itemId = clean(row.get("Item"), 20), action = row.get("Action").toLowerCase();
    if (!id) { errors.push(`Line ${row.line}: the request has no number.`); continue; }
    const priority = PRIORITIES.find((x) => x.toLowerCase() === (row.get("Priority") || "should").toLowerCase());
    if (!priority) { errors.push(`Line ${row.line}: Priority "${row.get("Priority")}" is not one of ${PRIORITIES.join(", ")}.`); continue; }
    const r = found.get(id) ?? { id, from: clean(row.get("From"), 40) || "Not named", title: clean(row.get("Title"), 120) || id, priority: priority as Priority, ops: [] };
    let op: Op | null = null;
    if (action === "add") {
      const item = readItem(row, itemId, errors);
      if (item && onPlan.has(itemId)) errors.push(`Line ${row.line}: ${itemId} is already on the plan. Use change.`);
      else if (item && added.has(itemId)) errors.push(`Line ${row.line}: ${itemId} is already added by ${added.get(itemId)}.`);
      else if (item && (item.kind === "field" || item.kind === "lane")) errors.push(`Line ${row.line}: a request cannot add a ${item.kind}.`);
      else if (item) { op = { action, item }; added.set(itemId, id); }
    } else if (action === "change" || action === "remove") {
      const was = onPlan.get(itemId);
      if (!was) errors.push(`Line ${row.line}: ${itemId || "the item"} is not on the plan.`);
      else if (action === "remove") {
        if (was.kind === "field") errors.push(`Line ${row.line}: the field cannot be removed.`);
        else op = { action, id: itemId };
      } else {
        const before = errors.length;
        const to: Partial<Omit<Item, "id" | "kind">> = {};
        for (const [k, column] of SIZES) { const n = number(row, column, errors); if (n !== undefined) to[k] = n; }
        const use = readUse(row, errors);
        if (use) to.use = use;
        if (row.get("Name")) to.name = clean(row.get("Name"), 60);
        if (errors.length === before && !Object.keys(to).length) errors.push(`Line ${row.line}: the row changes nothing.`);
        if (errors.length === before) op = { action, id: itemId, to };
      }
    } else errors.push(`Line ${row.line}: Action "${action}" is not one of add, change, remove.`);
    if (op) { r.ops.push(op); found.set(id, r); }
  }
  return { value: [...found.values()], errors };
}

const cell = (v: string | number | undefined) => String(v ?? "").replace(/[\t\r\n]+/g, " ").replace(/^"/, "'");
const table = (all: (string | number | undefined)[][]) => all.map((r) => r.map(cell).join("\t")).join("\n") + "\n";
const sizes = (i: Partial<Item>) => [i.name, i.kind, i.use, i.x, i.y, i.w, i.d, i.h];

export const planTable = (plan: Item[]) => table([PLAN_COLUMNS, ...plan.map((i) => [i.id, ...sizes(i)])]);
export const requestTable = (requests: Request[]) => table([REQUEST_COLUMNS, ...requests.flatMap((r) => r.ops.map((op) =>
  [r.id, r.from, r.priority, r.title, op.action, op.action === "add" ? op.item.id : op.id, ...sizes(op.action === "add" ? op.item : op.action === "change" ? op.to : {})]))]);
