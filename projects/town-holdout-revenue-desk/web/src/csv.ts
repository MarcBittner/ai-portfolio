import type { Arm, Change, Dataset, Row, Town } from "./types";

export const LIMITS = { towns: 1000, rows: 200_000, bytes: 20_000_000 };
const MAX_ERRORS = 8;

export function parseCsv(text: string): string[][] {
  const out: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  const s = text.replace(/^\ufeff/, "");
  const endRow = () => {
    row.push(cell); cell = "";
    if (row.some((c) => c.trim())) out.push(row.map((c) => c.trim()));
    row = [];
  };
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      if (c !== '"') cell += c; else if (s[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; } else if (c === ",") { row.push(cell); cell = ""; } else if (c === "\n") endRow(); else if (c !== "\r") cell += c;
  }
  if (quoted) throw new Error("a quote is opened and never closed");
  endRow();
  return out;
}

type Line = Record<string, string> & { line: string };

function table(name: string, text: string, columns: string[]): { lines: Line[]; errors: string[] } {
  if (text.length > LIMITS.bytes) return { lines: [], errors: [`${name}: the file is larger than 20 MB.`] };
  let cells: string[][];
  try { cells = parseCsv(text); } catch (e) { return { lines: [], errors: [`${name}: ${(e as Error).message}.`] }; }
  const head = (cells.shift() ?? []).map((h) => h.toLowerCase());
  const missing = columns.filter((c) => !head.includes(c));
  if (missing.length) return { lines: [], errors: [`${name}: the first line needs the columns ${columns.join(", ")}. Missing: ${missing.join(", ")}.`] };
  if (!cells.length) return { lines: [], errors: [`${name}: there are no rows under the first line.`] };
  return { lines: cells.map((c, i) => ({ ...Object.fromEntries(head.map((h, k) => [h, c[k] ?? ""])), line: String(i + 2) }) as Line), errors: [] };
}

const trim = (errors: string[]) => (errors.length > MAX_ERRORS ? [...errors.slice(0, MAX_ERRORS), `and ${errors.length - MAX_ERRORS} more lines.`] : errors);

const isDate = (s: string) => {
  const t = Date.parse(`${s}T00:00:00Z`);
  return /^\d{4}-\d\d-\d\d$/.test(s) && !Number.isNaN(t) && new Date(t).toISOString().startsWith(s);
};

function readTowns(text: string): { towns: Town[]; errors: string[] } {
  const { lines, errors } = table("Towns", text, ["town", "pair", "arm"]);
  const towns: Town[] = [], names = new Set<string>(), seats = new Set<string>();
  for (const l of lines) {
    const at = `Towns, line ${l.line}`, arm = l.arm.toLowerCase(), raw = (l.slots_filled_before ?? "").replace("%", ""), fill = raw === "" ? null : Number(raw);
    if (!l.town || !l.pair) errors.push(`${at}: town and pair must not be empty.`);
    else if (arm !== "change" && arm !== "holdout") errors.push(`${at}: arm is "${l.arm}", it must be change or holdout.`);
    else if (names.has(l.town)) errors.push(`${at}: ${l.town} is listed twice.`);
    else if (seats.has(`${arm} ${l.pair}`)) errors.push(`${at}: pair ${l.pair} already has a ${arm} town.`);
    else if (fill !== null && !(fill >= 0 && fill <= 100)) errors.push(`${at}: slots_filled_before must be a percentage from 0 to 100.`);
    else { names.add(l.town); seats.add(`${arm} ${l.pair}`); towns.push({ town: l.town, pair: l.pair, arm: arm as Arm, fill }); }
  }
  if (towns.length > LIMITS.towns) errors.push(`Towns: at most ${LIMITS.towns} towns.`);
  return { towns, errors };
}

export function readBilling(text: string, towns: Set<string>): { rows: Row[]; errors: string[] } {
  const { lines, errors } = table("Billing", text, ["id", "date", "town", "business", "product", "type", "amount"]);
  if (lines.length > LIMITS.rows) return { rows: [], errors: [`Billing: at most ${LIMITS.rows.toLocaleString("en-US")} rows.`] };
  const rows: Row[] = [], seen = new Map<string, Row>();
  for (const l of lines) {
    const at = `Billing, line ${l.line}`, amount = /^\$?\d+(\.\d{1,2})?$/.test(l.amount) ? Number(l.amount.replace("$", "")) : NaN, type = l.type.toLowerCase();
    if (!l.id || !l.business || !l.product) errors.push(`${at}: id, business and product must not be empty.`);
    else if (!isDate(l.date)) errors.push(`${at}: "${l.date}" is not a date like 2026-08-31.`);
    else if (!towns.has(l.town)) errors.push(`${at}: ${l.town || "an empty town"} is not in the towns file.`);
    else if (!["charge", "refund", "dispute"].includes(type)) errors.push(`${at}: type is "${l.type}", it must be charge, refund or dispute.`);
    else if (!(amount > 0)) errors.push(`${at}: the amount "${l.amount}" must be a plain number above zero. A refund is positive too.`);
    else {
      const row: Row = { id: l.id, date: l.date, town: l.town, business: l.business, product: l.product, type: type as Row["type"], cents: Math.round(amount * 100) };
      const old = seen.get(row.id);
      if (!old) { seen.set(row.id, row); rows.push(row); } else if (JSON.stringify(old) !== JSON.stringify(row)) errors.push(`${at}: id ${row.id} was used before for a different row.`);
    }
  }
  return { rows, errors: trim(errors) };
}

export function readDataset(change: Change, towns: string, billing: string, answers: string): { data: Dataset | null; errors: string[] } {
  const t = readTowns(towns);
  if (t.errors.length) return { data: null, errors: trim(t.errors) };
  const b = readBilling(billing, new Set(t.towns.map((x) => x.town)));
  if (b.errors.length) return { data: null, errors: b.errors };
  const a = answers.trim() ? table("Answers", answers, ["business", "answer"]) : { lines: [], errors: [] };
  if (a.errors.length) return { data: null, errors: a.errors };
  if (!b.rows.some((r) => r.product === change.product)) return { data: null, errors: [`Billing: no row has the product "${change.product}". Found: ${[...new Set(b.rows.map((r) => r.product))].slice(0, 5).join(", ")}.`] };
  return { data: { change, towns: t.towns, rows: b.rows, answers: Object.fromEntries(a.lines.map((l) => [l.business, l.answer])) }, errors: [] };
}

// A cell that starts like a formula would run when the file is opened in a spreadsheet.
const cell = (v: string | number | null) => { const s = String(v ?? ""); const safe = /^[=+\-@\t]/.test(s) ? `'${s}` : s; return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe; };
const lines = (head: string, rows: (string | number | null)[][]) => [head, ...rows.map((r) => r.map(cell).join(","))].join("\n");
export const writeTowns = (d: Dataset) => lines("town,pair,arm,slots_filled_before", d.towns.map((t) => [t.town, t.pair, t.arm, t.fill]));
export const writeBilling = (d: Dataset) => lines("id,date,town,business,product,type,amount", d.rows.map((r) => [r.id, r.date, r.town, r.business, r.product, r.type, (r.cents / 100).toFixed(2)]));
export const writeAnswers = (d: Dataset) => lines("business,answer", Object.entries(d.answers));
