import { KINDS, pageKey } from "./forecast";
import { MAX_REQUESTS } from "./plan";
import type { Shipped } from "./results";
import type { Features, Kind, QueryRow, WorkRequest } from "./types";

type Rec = { line: number; get: (k: string) => string };
const MAX_ROWS = 20000;

function split(text: string): { line: number; cells: string[] }[] {
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const tab = (clean.split("\n").find((l) => l.trim()) ?? "").includes("\t") ? "\t" : ",";
  const out: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const end = () => { cells.push(cell.trim()); if (cells.some(Boolean)) out.push({ line: start, cells }); cells = []; cell = ""; };
  for (let i = 0; i < clean.length; i++) {
    const c = clean[i];
    if (quoted) { if (c === '"' && clean[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else { if (c === "\n") line++; cell += c; } }
    else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === tab) { cells.push(cell.trim()); cell = ""; }
    else if (c === "\n") { end(); line++; start = line; }
    else cell += c;
  }
  if (quoted) throw new Error(`Line ${start}: a quote is never closed`);
  end();
  return out;
}

const ALIAS: Record<string, string> = {
  "top queries": "query", queries: "query", "top pages": "page", url: "page", "landing page": "page", "average position": "position", "avg. position": "position",
  "prior clicks": "prior_clicks", "previous clicks": "prior_clicks", "clicks (previous)": "prior_clicks", "ai overview": "ai_overview", request: "title", "asked by": "from",
};
function records(text: string, need: string[]): Rec[] {
  const rows = split(text);
  if (!rows.length) throw new Error("The text is empty");
  const head = rows[0].cells.map((h) => ALIAS[h.toLowerCase()] ?? h.toLowerCase());
  const missing = need.filter((n) => !head.includes(n));
  if (missing.length) throw new Error(`Line ${rows[0].line}: missing column ${missing.join(", ")}`);
  if (rows.length < 2) throw new Error("Only a header row, no data");
  if (rows.length > MAX_ROWS) throw new Error(`Too many rows: ${rows.length}, the limit is ${MAX_ROWS}`);
  return rows.slice(1).map((r) => ({ line: r.line, get: (k) => { const i = head.indexOf(k); return i < 0 ? "" : r.cells[i] ?? ""; } }));
}
const bad = (r: Rec, why: string): never => { throw new Error(`Line ${r.line}: ${why}`); };
function number(r: Rec, k: string, min = 0): number {
  const raw = r.get(k), n = Number(raw.replace(/,/g, ""));
  if (!raw || !Number.isFinite(n) || n < min) bad(r, `${k} "${raw}" is not a number of ${min} or more`);
  return n;
}
function yes(r: Rec, k: string, fallback?: boolean): boolean {
  const v = r.get(k).toLowerCase();
  if (["yes", "y", "true", "1"].includes(v)) return true;
  if (["no", "n", "false", "0"].includes(v)) return false;
  if (!v && fallback !== undefined) return fallback;
  return bad(r, `${k} "${v}" must be yes or no`);
}
function kindOf(r: Rec): Kind {
  const k = r.get("kind").toLowerCase();
  if (!Object.hasOwn(KINDS, k)) bad(r, `kind "${k}" is not one of ${Object.keys(KINDS).join(", ")}`);
  return k as Kind;
}

export function parseRows(text: string): QueryRow[] {
  const byKey = new Map<string, QueryRow>();
  for (const r of records(text, ["query", "page", "clicks", "impressions", "position"])) {
    const query = r.get("query").toLowerCase(), page = pageKey(r.get("page"));
    if (!query || !page) bad(r, "query and page must be filled in");
    const clicks = number(r, "clicks"), impressions = number(r, "impressions"), position = number(r, "position", 1);
    if (clicks > impressions) bad(r, "more clicks than impressions");
    const prior = r.get("prior_clicks") ? number(r, "prior_clicks") : null;
    const key = `${query}|${page}`, was = byKey.get(key);
    if (!was) { byKey.set(key, { query, page, clicks, impressions, position, prior }); continue; }
    const total = was.impressions + impressions;
    byKey.set(key, {
      query, page, clicks: was.clicks + clicks, impressions: total,
      position: total ? (was.position * was.impressions + position * impressions) / total : Math.min(was.position, position),
      prior: was.prior === null && prior === null ? null : (was.prior ?? 0) + (prior ?? 0),
    });
  }
  return [...byKey.values()];
}

export function parseFeatures(text: string): Features {
  const out: Features = Object.create(null);
  for (const r of records(text, ["query", "ai_overview", "cited"])) {
    if (!r.get("query")) bad(r, "query must be filled in");
    out[r.get("query").toLowerCase()] = { aio: yes(r, "ai_overview"), cited: yes(r, "cited") };
  }
  return { ...out };
}

export const parsePages = (text: string) => [...new Set(text.split(/[\s|]+/).filter(Boolean).map(pageKey))];

export function parseTerms(text: string): { query: string; searches: number }[] {
  return text.split(/[|\n]/).map((t) => t.trim()).filter(Boolean).map((t) => {
    const m = /^(.+?)[:=]\s*([\d,]+)$/.exec(t);
    if (!m) throw new Error(`"${t}" must look like: search words: 1200`);
    return { query: m[1].trim().toLowerCase(), searches: Number(m[2].replace(/,/g, "")) };
  });
}

export function checkRequest(r: WorkRequest): string {
  if (!r.title.trim()) return "give the request a title";
  if (r.title.length > 140 || r.wording.length > 300) return "the title or wording is too long";
  if (!r.pages.length) return "name at least one page";
  if (r.pages.some((p) => !/^[^/\s]+\.[^/\s]+(\/|$)/.test(p))) return "write each page as a full address, such as https://www.site.example/page";
  const days = Object.values(r.days);
  if (days.some((d) => !Number.isFinite(d) || d < 0 || d > 30)) return "days must be from 0 to 30";
  if (!days.some((d) => d > 0)) return "no team days given, so it cannot be ranked against other work";
  return "";
}

export function parseRequests(text: string): WorkRequest[] {
  const recs = records(text, ["title", "kind", "pages", "dev", "content", "seo"]);
  if (recs.length > MAX_REQUESTS) throw new Error(`Too many requests: ${recs.length}, the limit is ${MAX_REQUESTS}`);
  return recs.map((r, i) => {
    let terms: WorkRequest["terms"] = [];
    try { terms = parseTerms(r.get("terms")); } catch (e) { bad(r, (e as Error).message); }
    const out: WorkRequest = {
      id: `r${i + 1}`, title: r.get("title"), from: r.get("from"), kind: kindOf(r), pages: parsePages(r.get("pages")), wording: r.get("wording"),
      sells: yes(r, "sells", false), days: { dev: number(r, "dev"), content: number(r, "content"), seo: number(r, "seo") }, terms, pinned: false,
    };
    const why = checkRequest(out);
    if (why) bad(r, why);
    return out;
  });
}

export function parseResults(text: string): Shipped[] {
  const by = new Map<string, Shipped>();
  for (const r of records(text, ["change", "kind", "forecast", "phase", "branded", "changed", "comparison"])) {
    const change = r.get("change"), kind = kindOf(r), forecast = number(r, "forecast"), phase = r.get("phase").toLowerCase();
    if (!change) bad(r, "change must be filled in");
    if (phase !== "before" && phase !== "after") bad(r, `phase "${phase}" must be before or after`);
    const s = by.get(change) ?? { change, kind, forecast, weeks: [] };
    if (s.kind !== kind || s.forecast !== forecast) bad(r, `kind and forecast must be the same on every line of "${change}"`);
    s.weeks.push({ phase: phase as "before" | "after", branded: number(r, "branded"), changed: number(r, "changed"), comparison: number(r, "comparison") });
    by.set(change, s);
  }
  return [...by.values()];
}
