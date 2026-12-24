import { isDate } from "./dates";

export interface Column { name: string; date?: boolean; number?: boolean }
export type Row = Record<string, string>;
export interface Table { rows: Row[]; errors: string[] }

export const MAX_CHARS = 2_000_000;
const MAX_ERRORS = 5;

function records(text: string, sep: string): { cells: string[]; line: number }[] | null {
  const out: { cells: string[]; line: number }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) out.push({ cells: cells.map((c) => c.trim()), line: start });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') cell += c;
      else if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === sep) { cells.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); start = line; }
    else cell += c;
  }
  if (quoted) return null;
  endRow();
  return out;
}

/** The first column is the key and may not be blank. Extra columns are ignored. */
export function parseTable(raw: string, columns: Column[], label: string): Table {
  const fail = (e: string): Table => ({ rows: [], errors: [`${label}: ${e}`] });
  if (raw.length > MAX_CHARS) return fail("the file is over 2 MB.");
  const text = raw.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  if (!text.trim()) return fail("the file is empty.");
  const first = text.trimStart().split("\n")[0];
  const sep = first.includes("\t") ? "\t" : first.includes(";") && !first.includes(",") ? ";" : ",";
  const recs = records(text, sep);
  if (!recs) return fail("a quote is opened and never closed.");
  const head = recs[0].cells.map((h) => h.toLowerCase().replace(/[\s-]+/g, "_"));
  const missing = columns.filter((c) => !head.includes(c.name)).map((c) => c.name);
  if (missing.length) return fail(`column ${missing.join(", ")} is missing from the first line.`);

  const errors: string[] = [], rows: Row[] = [];
  let more = 0;
  const err = (e: string) => { if (errors.length < MAX_ERRORS) errors.push(`${label}, ${e}`); else more++; };
  for (const { cells, line } of recs.slice(1)) {
    if (cells.slice(head.length).some(Boolean)) err(`line ${line}: more cells than the first line has. Put quotes around text that holds a comma.`);
    const row: Row = {};
    for (const c of columns) {
      const v = cells[head.indexOf(c.name)] ?? "";
      if (c.date && v && !isDate(v)) err(`line ${line}: ${c.name} "${v}" is not a date. Write it as YYYY-MM-DD.`);
      if (c.number && v && !/^\d+$/.test(v)) err(`line ${line}: ${c.name} "${v}" is not a whole number.`);
      row[c.name] = v;
    }
    if (!row[columns[0].name]) err(`line ${line}: ${columns[0].name} is blank.`);
    rows.push(row);
  }
  if (more) errors.push(`${label}: ${more} more problems like these.`);
  return { rows, errors };
}
