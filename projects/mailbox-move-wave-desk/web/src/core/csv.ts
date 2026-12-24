/** Reads what Export-Csv writes: quoted fields, a BOM, a #TYPE line from PowerShell 5, comma or semicolon. */
export interface Row {
  line: number;
  get(...names: string[]): string;
}
export interface Table {
  headers: string[];
  rows: Row[];
}

const norm = (s: string) => s.trim().toLowerCase().replace(/[\s_-]/g, "");

export function parseCsv(text: string): Table {
  const src = text.replace(/^\uFEFF/, "").replace(/^#TYPE[^\n]*\n/i, "\n");
  const firstLine = src.split("\n").find((l) => l.trim()) ?? "";
  const sep = !firstLine.includes(",") && firstLine.includes(";") ? ";" : !firstLine.includes(",") && firstLine.includes("\t") ? "\t" : ",";
  const records: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) records.push({ line: start, cells });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && cell === "") quoted = true;
    else if (c === sep) { cells.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); start = line; }
    else if (c !== "\r") cell += c;
  }
  if (quoted) throw new Error(`A quote opened on line ${start} is never closed.`);
  endRow();
  const head = records.shift();
  if (!head) throw new Error("The file is empty.");
  const headers = head.cells.map(norm);
  return {
    headers,
    rows: records.map((r) => ({
      line: r.line,
      get(...names: string[]) {
        for (const n of names) {
          const at = headers.indexOf(norm(n));
          if (at >= 0) return (r.cells[at] ?? "").trim();
        }
        return "";
      },
    })),
  };
}

/** Quotes a field, and defuses text a spreadsheet would run as a formula. */
export function toCsv(head: string[], rows: (string | number)[][]): string {
  const field = (v: string | number) => {
    let s = String(v);
    if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
    return /[",\n\r]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  };
  return [head, ...rows].map((r) => r.map(field).join(",")).join("\r\n") + "\r\n";
}
