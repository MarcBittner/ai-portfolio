import type { AnswerMark, ExportRow, RevenueRow, TrackerRow } from "./types";

export const MAX_ROWS = 100_000;

export function normalisePage(raw: string): string {
  const s = raw.trim().replace(/^https?:\/\//i, "").replace(/#.*$/, "");
  const i = s.indexOf("/");
  if (i < 0) return s.toLowerCase() + "/";
  return s.slice(0, i).toLowerCase() + s.slice(i);
}

function table(text: string): { cells: string[][]; delimiter: string } {
  const src = text.replace(/^\uFEFF/, "");
  if (!src.trim()) throw new Error("The box is empty. Paste rows with a header line.");
  const head = src.trimStart().split(/\r?\n/, 1)[0];
  const delimiter = ["\t", ";", ","].map((d) => [d, head.split(d).length] as const).sort((a, b) => b[1] - a[1])[0][0];
  const cells: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  const endRow = () => {
    row.push(cell);
    cells.push(row);
    row = [];
    cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (ch === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (ch === delimiter) { row.push(cell); cell = ""; }
    else if (ch === "\n") endRow();
    else if (ch !== "\r") cell += ch;
  }
  if (quoted) throw new Error("A quote mark is opened and never closed.");
  if (cell || row.length) endRow();
  if (cells.length > MAX_ROWS + 1) throw new Error(`More than ${MAX_ROWS.toLocaleString("en-US")} rows. Filter the export to the pages that matter.`);
  return { cells, delimiter };
}

function columns(header: string[], names: Record<string, string[]>): Record<string, number> {
  const clean = header.map((h) => h.trim().toLowerCase().replace(/[\s_-]+/g, " "));
  return Object.fromEntries(Object.entries(names).map(([key, options]) => [key, clean.findIndex((h) => options.includes(h))]));
}

function need(cols: Record<string, number>, keys: string[], hint: string) {
  const missing = keys.filter((k) => cols[k] < 0);
  if (missing.length) throw new Error(`No ${missing.join(" or ")} column found. ${hint}`);
}

function number(raw: string | undefined, delimiter: string): number {
  let s = (raw ?? "").trim().replace(/[$€£%\s]/g, "");
  s = delimiter === ";" && /^\d+(\.\d{3})*,\d+$/.test(s) ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
  return s === "" ? NaN : Number(s);
}

const blank = (cells: string[]) => cells.every((c) => !c.trim());

export function parseExport(text: string): { rows: ExportRow[]; skipped: string[]; days: number | null } {
  const { cells, delimiter } = table(text);
  const cols = columns(cells[0], {
    page: ["page", "top pages", "landing page", "url", "address", "pages"],
    query: ["query", "top queries", "queries", "keyword", "search query"],
    clicks: ["clicks", "url clicks"],
    impressions: ["impressions"],
    position: ["position", "average position", "avg position", "avg. position"],
    date: ["date", "day"],
  });
  need(cols, ["page", "query", "clicks", "impressions", "position"],
    "The desk needs page and query on the same row, which the Search Console API or its Sheets add-on gives. The plain Performance download splits them.");
  const merged = new Map<string, ExportRow>();
  const skipped: string[] = [];
  const dates = new Set<string>();
  cells.slice(1).forEach((c, i) => {
    if (blank(c)) return;
    const skip = (why: string) => skipped.push(`Line ${i + 2}: ${why}.`);
    const page = (c[cols.page] ?? "").trim();
    const [clicks, impressions, position] = [cols.clicks, cols.impressions, cols.position].map((k) => number(c[k], delimiter));
    if (!page) return skip("no page");
    if (![clicks, impressions, position].every(Number.isFinite)) return skip("clicks, impressions or position is not a number");
    if (clicks < 0 || clicks > impressions) return skip("more clicks than impressions");
    if (impressions > 0 && position < 1) return skip("position is below 1");
    if (impressions === 0) return;
    if (cols.date >= 0) dates.add(c[cols.date].trim());
    const raw = (c[cols.query] ?? "").trim().toLowerCase().replace(/\s+/g, " ");
    const query = /^\(?(anonymi[sz]ed( queries)?|other|not provided)\)?$/.test(raw) ? "" : raw;
    const key = normalisePage(page) + "\n" + query;
    const old = merged.get(key);
    if (!old) merged.set(key, { page: normalisePage(page), query, clicks, impressions, position });
    else {
      old.position = (old.position * old.impressions + position * impressions) / (old.impressions + impressions);
      old.clicks += clicks;
      old.impressions += impressions;
    }
  });
  if (!merged.size) throw new Error(skipped.length ? `No usable row. ${skipped[0]}` : "There is a header but no rows.");
  return { rows: [...merged.values()], skipped, days: dates.size || null };
}

export function parseTracker(text: string): { rows: TrackerRow[]; skipped: string[] } {
  if (!text.trim()) return { rows: [], skipped: [] };
  const { cells } = table(text);
  const cols = columns(cells[0], {
    query: ["query", "keyword", "prompt"], aio_before: ["aio before"], aio_now: ["aio now"],
    chatgpt: ["chatgpt"], perplexity: ["perplexity"], gemini: ["gemini"],
  });
  need(cols, ["query", "aio_before", "aio_now"], "Use the header query,aio_before,aio_now,chatgpt,perplexity,gemini.");
  const rows = new Map<string, TrackerRow>();
  const skipped: string[] = [];
  cells.slice(1).forEach((c, i) => {
    if (blank(c)) return;
    const get = (k: string) => (cols[k] < 0 ? "" : (c[cols[k]] ?? "").trim().toLowerCase());
    const bad = ["aio_before", "aio_now"].map(get).find((v) => !["none", "shown", "cited"].includes(v))
      ?? ["chatgpt", "perplexity", "gemini"].map(get).find((v) => !["", "cited", "not cited"].includes(v));
    if (bad !== undefined || !get("query")) {
      skipped.push(`Line ${i + 2}: ${get("query") ? `"${bad}" is not one of none, shown, cited (or cited, not cited for an assistant)` : "no query"}.`);
      return;
    }
    const mark = (k: string) => (get(k) === "" ? null : get(k) === "cited");
    const query = get("query").replace(/\s+/g, " ");
    rows.set(query, {
      query, before: get("aio_before") as AnswerMark, now: get("aio_now") as AnswerMark,
      chatgpt: mark("chatgpt"), perplexity: mark("perplexity"), gemini: mark("gemini"),
    });
  });
  return { rows: [...rows.values()], skipped };
}

export function parseRevenue(text: string): { rows: RevenueRow[]; skipped: string[] } {
  if (!text.trim()) return { rows: [], skipped: [] };
  const { cells, delimiter } = table(text);
  const cols = columns(cells[0], { page: ["page", "landing page", "url"], sessions: ["sessions", "visits"], revenue: ["revenue", "total revenue", "sales"] });
  need(cols, ["page", "sessions", "revenue"], "Use the header page,sessions,revenue.");
  const rows: RevenueRow[] = [];
  const skipped: string[] = [];
  cells.slice(1).forEach((c, i) => {
    if (blank(c)) return;
    const [sessions, revenue] = [number(c[cols.sessions], delimiter), number(c[cols.revenue], delimiter)];
    if (!(c[cols.page] ?? "").trim() || !(sessions >= 0) || !(revenue >= 0)) skipped.push(`Line ${i + 2}: page, sessions or revenue is missing.`);
    else rows.push({ page: normalisePage(c[cols.page]), sessions, revenue });
  });
  return { rows, skipped };
}
