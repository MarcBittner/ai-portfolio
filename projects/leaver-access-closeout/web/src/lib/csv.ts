export type Row = Record<string, string>;
/** `keys` are the cleaned header names used to read a row; `lines` are the line numbers in the file. */
export interface Table { headers: string[]; keys: string[]; rows: Row[]; lines: number[]; }

const clean = (h: string) => h.replace(/\[[^\]]*\]/g, "").trim().toLowerCase();

function delimiter(line: string): string {
  return [",", ";", "\t"].map((d) => [d, line.split(d).length] as const).sort((a, b) => b[1] - a[1])[0][0];
}

export function parseTable(input: string): Table {
  const text = input.replace(/^\uFEFF/, "");
  if (!text.trim()) throw new Error("The file is empty.");
  const skip = /^#TYPE[^\n]*\n/i.exec(text)?.[0] ?? "";
  const body = text.slice(skip.length);
  const sep = delimiter(body.split("\n", 1)[0]);
  const records: { cells: string[]; line: number }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = skip ? 2 : 1, start = line;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) records.push({ cells, line: start });
    cells = []; cell = "";
  };
  for (let i = 0; i < body.length; i++) {
    const c = body[i];
    if (quoted) {
      if (c === '"' && body[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else { if (c === "\n") line++; if (c !== "\r") cell += c; }
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === sep) { cells.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); line++; start = line; }
    else if (c !== "\r") cell += c;
  }
  if (quoted) throw new Error(`A quote opened in the record on line ${start} is never closed.`);
  endRow();
  const head = records.shift()!;
  const headers = head.cells.map((h) => h.trim()), keys = headers.map(clean);
  return {
    headers, keys, lines: records.map((r) => r.line),
    rows: records.map((r) => Object.fromEntries(keys.map((k, i) => [k, (r.cells[i] ?? "").trim()]))),
  };
}

const cellOut = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
export const csvLines = (rows: string[][]) => rows.map((r) => r.map(cellOut).join(",")).join("\n") + "\n";
export const toCsv = (t: Pick<Table, "headers" | "keys" | "rows">) =>
  csvLines([t.headers, ...t.rows.map((r) => t.keys.map((k) => r[k] ?? ""))]);
