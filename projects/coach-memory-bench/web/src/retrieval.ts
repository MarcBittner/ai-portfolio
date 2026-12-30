import type { PGlite } from "@electric-sql/pglite";
import type { Memory } from "./data";

export interface Settings {
  method: "recent" | "search";
  limit: number;
  recency: number;
  skipOutdated: boolean;
  skipBlocked: boolean;
}

export const LIVE: Settings = { method: "recent", limit: 4, recency: 1, skipOutdated: false, skipBlocked: false };
export const CANDIDATE: Settings = { method: "search", limit: 4, recency: 0.3, skipOutdated: true, skipBlocked: false };

export interface Scored extends Memory {
  textRank: number;
  score: number;
  used: boolean;
  why: string;
}

export interface Retrieval { rows: Scored[]; used: Scored[]; ms: number; tokens: number; sql: string }

const MIN_SCORE = 0.25;

export function terms(message: string): string {
  const words = message.toLowerCase().replace(/['’]\w+/g, "").match(/[a-z0-9]{3,}/g) ?? [];
  return [...new Set(words)].join(" | ");
}

export const SEARCH_SQL = `select id, member, kind, text, topics, age, outdated, blocked,
  case when $2 = '' then 0 else ts_rank(search, to_tsquery('english', $2)) end as "textRank"
from memory
where member = $1
order by age, id`;

export const tokensOf = (rows: Memory[]): number =>
  rows.reduce((n, r) => n + Math.ceil(`- (${r.kind}, ${r.age} days ago) ${r.text}`.length / 4), 0);

export async function retrieve(db: PGlite, member: string, message: string, s: Settings): Promise<Retrieval> {
  const start = performance.now();
  const r = await db.query<Memory & { textRank: number }>(SEARCH_SQL, [member, terms(message)]);
  const ms = performance.now() - start;
  const top = Math.max(0, ...r.rows.map((x) => x.textRank));
  const rows: Scored[] = r.rows.map((x) => {
    const match = top > 0 ? x.textRank / top : 0;
    const standing = x.kind === "goal" || x.kind === "commitment" ? 0.15 : 0;
    const score = s.method === "recent" ? 1 / (1 + x.age) : match + standing * (match > 0 ? 1 : 0) + s.recency * Math.exp(-x.age / 30) * (match > 0 ? 1 : 0.2);
    const skip = s.skipOutdated && x.outdated ? "left out: outdated" : s.skipBlocked && x.blocked ? "left out: member asked not to raise it" : "";
    return { ...x, score, used: false, why: skip };
  });
  rows.sort((a, b) => b.score - a.score || a.age - b.age || a.id.localeCompare(b.id));
  let taken = 0;
  for (const row of rows) {
    if (row.why) continue;
    if (s.method === "search" && row.score < MIN_SCORE) row.why = "left out: not related to this message";
    else if (taken >= s.limit) row.why = `left out: over the limit of ${s.limit}`;
    else {
      taken += 1;
      row.used = true;
      row.why = s.method === "recent" ? "used: one of the newest" : row.textRank > 0 ? "used: matches the message" : "used: recent";
    }
  }
  const used = rows.filter((x) => x.used);
  return { rows, used, ms, tokens: tokensOf(used), sql: SEARCH_SQL };
}
