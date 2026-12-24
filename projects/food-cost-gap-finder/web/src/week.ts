/** The files of one week: their columns, how they are read, and what is wrong with them. */

export type Store = { store: string; warehouse: string };
export type Item = { item: string; unit: string; cost: number; case_size: number; other_names: string };
/** How one case on an invoice becomes stock units. `warehouse` is "all", a warehouse, or "store:<name>". */
export type Pack = { code: string; item: string; warehouse: string; units_per_case: number; from: string };
export type Invoice = { row: number; store: string; invoice: string; date: string; code: string; description: string; cases: number; price_per_case: number };
export type Order = { store: string; order: string; date: string; code: string; cases: number; invoice: string };
export type Transfer = { transfer: string; date: string; item: string; qty: number; from_store: string; to_store: string; sent_posted: string; received_posted: string };
export type Count = { store: string; item: string; opening_qty: number; opening_unit: string; closing_qty: number; closing_unit: string };
export type Sale = { store: string; menu_item: string; sold: number };
export type Recipe = { menu_item: string; item: string; qty: number };
export type Waste = { store: string; date: string; item: string; qty: number; reason: string };
export type Note = { note: string; store: string; date: string; text: string };

export type Week = {
  stores: Store[]; items: Item[]; packs: Pack[]; invoices: Invoice[]; orders: Order[]; transfers: Transfer[];
  counts: Count[]; sales: Sale[]; recipes: Recipe[]; waste: Waste[]; notes: Note[];
};
export type FileName = keyof Week;
export type Files = Record<FileName, string>;

type Kind = "text" | "optional" | "number" | "positive" | "date" | "optional date" | "yes/no" | "store" | "item" | "code";
export const COLUMNS: Record<FileName, Record<string, Kind>> = {
  stores: { store: "text", warehouse: "text" },
  items: { item: "text", unit: "text", cost: "positive", case_size: "positive", other_names: "optional" },
  packs: { code: "text", item: "item", warehouse: "text", units_per_case: "positive", from: "optional date" },
  invoices: { store: "store", invoice: "text", date: "date", code: "code", description: "optional", cases: "number", price_per_case: "number" },
  orders: { store: "store", order: "text", date: "date", code: "code", cases: "positive", invoice: "optional" },
  transfers: { transfer: "text", date: "date", item: "item", qty: "positive", from_store: "store", to_store: "store", sent_posted: "yes/no", received_posted: "yes/no" },
  counts: { store: "store", item: "item", opening_qty: "number", opening_unit: "text", closing_qty: "number", closing_unit: "text" },
  sales: { store: "store", menu_item: "text", sold: "number" },
  recipes: { menu_item: "text", item: "item", qty: "positive" },
  waste: { store: "store", date: "date", item: "item", qty: "number", reason: "optional" },
  notes: { note: "text", store: "store", date: "date", text: "text" },
};
export const FILE_NAMES = Object.keys(COLUMNS) as FileName[];
export const MAX_CHARS = 400_000;

/** Rows of cells with the line each row starts on. Quoted cells may hold commas, quotes and line breaks. */
export function cells(text: string): { line: number; cells: string[] }[] {
  const out: { line: number; cells: string[] }[] = [];
  let row: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    row.push(cell.trim());
    if (row.some((c) => c !== "")) out.push({ line: start, cells: row });
    row = []; cell = ""; start = line;
  };
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (ch === "\n") line++;
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (ch === '"' && cell.trim() === "") { quoted = true; cell = ""; }
    else if (ch === ",") { row.push(cell.trim()); cell = ""; }
    else if (ch === "\n") endRow();
    else cell += ch;
  }
  endRow();
  return out;
}

const realDate = (s: string) => /^\d{4}-\d\d-\d\d$/.test(s) && !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().slice(0, 10) === s;

export function readWeek(files: Files): { week: Week | null; problems: string[] } {
  const problems: string[] = [];
  const say = (file: string, line: number, what: string) => problems.push(`${file}, line ${line}: ${what}`);
  const known: Record<"store" | "item" | "code", Set<string>> = { store: new Set(), item: new Set(), code: new Set() };
  const week = {} as Record<FileName, unknown[]>;
  for (const name of FILE_NAMES) {
    const cols = COLUMNS[name];
    week[name] = [];
    if (files[name].length > MAX_CHARS) { say(name, 1, "the file is longer than 400,000 characters"); continue; }
    const [head, ...rows] = cells(files[name]);
    const header = head?.cells.map((c) => c.toLowerCase()) ?? [];
    const missing = Object.keys(cols).filter((c) => !header.includes(c));
    if (missing.length) { say(name, 1, `the first line needs the column${missing.length > 1 ? "s" : ""} ${missing.join(", ")}`); continue; }
    const seen = new Set<string>();
    rows.forEach((r, index) => {
      const rec: Record<string, string | number> = { row: index };
      let good = true;
      const bad = (what: string) => { good = false; say(name, r.line, what); };
      for (const [col, kind] of Object.entries(cols)) {
        const v = r.cells[header.indexOf(col)] ?? "";
        rec[col] = v;
        if (kind === "number" || kind === "positive") {
          const n = Number(v);
          if (v === "" || !Number.isFinite(n) || Math.abs(n) > 1e7) bad(`${col} "${v}" is not a number`);
          else if (n < 0 || (kind === "positive" && n === 0)) bad(`${col} must be ${kind === "positive" ? "more than 0" : "0 or more"}`);
          rec[col] = n;
        } else if (kind === "date" || (kind === "optional date" && v)) {
          if (!realDate(v)) bad(`${col} "${v}" is not a date like 2026-12-07`);
        } else if (kind === "yes/no") {
          if (!/^(yes|no)$/i.test(v)) bad(`${col} must be yes or no`);
          rec[col] = v.toLowerCase();
        } else if (kind === "text" && !v) bad(`${col} is empty`);
        else if ((kind === "store" || kind === "item" || kind === "code") && !known[kind].has(v)) {
          bad(`${kind} "${v}" is not in ${kind === "store" ? "stores" : kind === "item" ? "items" : "packs"}`);
        }
      }
      if (name === "counts" && good) {
        const unit = (week.items as Item[]).find((i) => i.item === rec.item)!.unit;
        for (const col of ["opening_unit", "closing_unit"]) if (rec[col] !== unit && rec[col] !== "case") bad(`${col} must be ${unit} or case`);
      }
      const key = name === "stores" ? rec.store : name === "items" ? rec.item : name === "counts" ? `${rec.store} / ${rec.item}`
        : name === "recipes" ? `${rec.menu_item} / ${rec.item}` : name === "notes" ? rec.note : name === "transfers" ? rec.transfer : null;
      if (good && key !== null) {
        if (seen.has(String(key))) bad(`${key} is in the file twice`);
        seen.add(String(key));
      }
      if (!good) return;
      week[name].push(rec);
      if (name === "stores") known.store.add(String(rec.store));
      if (name === "items") known.item.add(String(rec.item));
      if (name === "packs") known.code.add(String(rec.code));
    });
    if (!week[name].length && ["stores", "items", "packs", "counts", "sales", "recipes"].includes(name) && !problems.some((p) => p.startsWith(name))) {
      say(name, 1, "there are no rows");
    }
  }
  return problems.length ? { week: null, problems } : { week: week as unknown as Week, problems };
}
