export interface Table {
  header: string[];
  rows: { line: number; cells: string[] }[];
}

/** Reads comma, semicolon or tab separated text with quoted cells. */
export function readTable(text: string): Table {
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const first = src.slice(0, src.indexOf("\n") < 0 ? undefined : src.indexOf("\n"));
  const sep = ["\t", ";", ","].reduce((a, b) => (first.split(b).length > first.split(a).length ? b : a));
  const rows: Table["rows"] = [];
  let cells: string[] = [], value = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    cells.push(value.trim());
    if (cells.some((c) => c !== "")) rows.push({ line: start, cells });
    cells = [];
    value = "";
  };
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (ch === "\n") line++;
    if (quoted) {
      if (ch !== '"') value += ch;
      else if (src[i + 1] === '"') { value += '"'; i++; }
      else quoted = false;
    } else if (ch === '"') quoted = true;
    else if (ch === sep) { cells.push(value.trim()); value = ""; }
    else if (ch === "\n") { endRow(); start = line; }
    else value += ch;
  }
  endRow();
  const head = rows.shift();
  return { header: head?.cells ?? [], rows };
}

export function cell(value: string | number): string {
  let s = String(value);
  if (/^[=+\-@\t]/.test(s) && Number.isNaN(Number(s))) s = `'${s}`;
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export const toCsv = (rows: (string | number)[][]): string => `${rows.map((r) => r.map(cell).join(",")).join("\n")}\n`;
