export function parseCsv(text: string): { line: number; cells: string[] }[] {
  const rows: { line: number; cells: string[] }[] = [];
  const src = text.replace(/^\uFEFF/, "");
  // Cells copied from a spreadsheet arrive with tabs.
  const first = src.trimStart().split("\n", 1)[0], comma = first.includes("\t") && !first.includes(",") ? "\t" : ",";
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ line: start, cells: cells.map((c) => c.trim()) });
    cells = []; cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; } else if (c === comma) { cells.push(cell); cell = ""; } else if (c === "\n") { endRow(); start = line; } else if (c !== "\r") cell += c;
  }
  if (quoted) throw new Error(`A quoted value that starts in the row on line ${start} is never closed.`);
  endRow();
  return rows;
}

const quote = (s: string) => (/[",\n\r]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
export const toCsv = (rows: (string | number)[][]) => rows.map((r) => r.map((c) => quote(String(c))).join(",")).join("\n") + "\n";
