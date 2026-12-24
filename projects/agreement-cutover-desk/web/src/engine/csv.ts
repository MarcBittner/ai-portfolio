export type Row = Record<string, string>;

/** Returns the rows, or a message when a quote is never closed. */
export function parseCsv(text: string): string[][] | string {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  const src = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c !== '"') cell += c;
      else if (src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && cell.trim() === "") { quoted = true; cell = ""; }
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (quoted) return "A quote is opened and never closed";
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.some((x) => x.trim() !== ""));
}

const quote = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);

export const toCsv = (columns: readonly string[], rows: (string | number)[][]) =>
  [columns, ...rows].map((r) => r.map((v) => quote(String(v))).join(",")).join("\n") + "\n";

export const toRows = (cells: string[][]): Row[] =>
  cells.slice(1).map((r) => Object.fromEntries(cells[0].map((h, i) => [h.trim(), (r[i] ?? "").trim()])));
