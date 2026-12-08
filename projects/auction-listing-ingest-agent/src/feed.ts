import { FEED_FORMAT } from "./data";
import { FeedId, RawRecord } from "./types";

export function parseFeed(feed: FeedId, text: string): RawRecord[] {
  if (FEED_FORMAT[feed] === "csv") {
    const lines = text.split(/\r?\n/).filter((l) => l.trim());
    if (lines.length < 2) return [];
    const cols = lines[0].split(";").map((c) => c.trim());
    return lines.slice(1).map((l) => {
      const cells = l.split(";");
      return Object.fromEntries(cols.map((c, i) => [c, (cells[i] ?? "").trim()]));
    });
  }
  const body = JSON.parse(text) as unknown;
  if (Array.isArray(body)) return body as RawRecord[];
  if (body && typeof body === "object") {
    for (const v of Object.values(body)) {
      if (Array.isArray(v) && v.length && typeof v[0] === "object") return v as RawRecord[];
    }
  }
  return [];
}

export function getPath(rec: RawRecord, path: string): unknown {
  let cur: unknown = rec;
  for (const part of path.split(".")) {
    if (cur && typeof cur === "object" && part in (cur as object)) cur = (cur as Record<string, unknown>)[part];
    else return undefined;
  }
  return cur;
}

export function leafPaths(records: RawRecord[]): string[] {
  const seen = new Set<string>();
  const walk = (o: unknown, prefix: string) => {
    if (o && typeof o === "object" && !Array.isArray(o)) {
      for (const [k, v] of Object.entries(o)) walk(v, prefix ? `${prefix}.${k}` : k);
    } else if (prefix) seen.add(prefix);
  };
  for (const r of records) walk(r, "");
  return [...seen];
}

export function parseNum(v: unknown): number | null {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  if (typeof v !== "string") return null;
  let s = v.replace(/[^\d.,-]/g, "");
  if (!/\d/.test(s)) return null;
  const dot = s.lastIndexOf("."), comma = s.lastIndexOf(",");
  if (dot >= 0 && comma >= 0) {
    s = dot > comma ? s.replace(/,/g, "") : s.replace(/\./g, "").replace(",", ".");
  } else if (comma >= 0) {
    s = /,\d{3}$/.test(s) ? s.replace(/,/g, "") : s.replace(",", ".");
  }
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}
