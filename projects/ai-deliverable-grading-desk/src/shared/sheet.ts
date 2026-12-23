type Grid = (string | number)[][];
export type Value = number | string;

export const cellName = (row: number, col: number) => `${String.fromCharCode(65 + col)}${row + 1}`;

export function parseCell(name: string): [number, number] | null {
  const m = /^([A-Z])([1-9]\d*)$/.exec(name);
  return m ? [Number(m[2]) - 1, m[1]!.charCodeAt(0) - 65] : null;
}

/** The subset of spreadsheet formulas the tasks use: + - * / ( ), cell refs, SUM and AVERAGE. */
export function evaluate(grid: Grid, input: string, seen: Set<string> = new Set()): number {
  const tokens = input.replace(/^=/, "").toUpperCase().match(/SUM|AVERAGE|[A-Z]\d+|\d+(\.\d+)?|\S/g) ?? [];
  let i = 0;
  const peek = () => tokens[i];
  const take = (want?: string) => {
    const t = tokens[i++];
    if (t === undefined || (want && t !== want)) throw new Error("formula is not complete");
    return t;
  };
  const ref = (name: string): number => {
    const at = parseCell(name);
    const raw = at && grid[at[0]]?.[at[1]];
    if (raw === undefined || raw === null) throw new Error(`${name} is empty`);
    if (typeof raw === "number") return raw;
    if (!raw.startsWith("=")) throw new Error(`${name} is not a number`);
    if (seen.has(name)) throw new Error("circular reference");
    return evaluate(grid, raw, new Set(seen).add(name));
  };
  const range = (): number[] => {
    const a = parseCell(take());
    take(":");
    const b = parseCell(take());
    if (!a || !b) throw new Error("bad range");
    const out: number[] = [];
    for (let r = a[0]; r <= b[0]; r++) for (let c = a[1]; c <= b[1]; c++) out.push(ref(cellName(r, c)));
    if (!out.length) throw new Error("empty range");
    return out;
  };
  const factor = (): number => {
    const t = take();
    if (t === "-") return -factor();
    if (t === "(") {
      const v = sum();
      take(")");
      return v;
    }
    if (t === "SUM" || t === "AVERAGE") {
      take("(");
      const values = range();
      take(")");
      const total = values.reduce((x, y) => x + y, 0);
      return t === "SUM" ? total : total / values.length;
    }
    if (/^\d/.test(t)) return Number(t);
    return ref(t);
  };
  const product = (): number => {
    let v = factor();
    while (peek() === "*" || peek() === "/") v = take() === "*" ? v * factor() : v / factor();
    return v;
  };
  const sum = (): number => {
    let v = product();
    while (peek() === "+" || peek() === "-") v = take() === "+" ? v + product() : v - product();
    return v;
  };
  const value = sum();
  if (i !== tokens.length) throw new Error("unexpected text in formula");
  if (!Number.isFinite(value)) throw new Error("division by zero");
  return value;
}

export function display(grid: Grid, row: number, col: number): Value {
  const raw = grid[row]?.[col] ?? "";
  if (typeof raw === "string" && raw.startsWith("=")) {
    try {
      return Math.round(evaluate(grid, raw) * 10) / 10;
    } catch {
      return "#ERROR";
    }
  }
  return raw;
}

export function toCsv(grid: Grid): string {
  return grid
    .map((r) => r.map((v) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v))).join(","))
    .join("\r\n");
}
