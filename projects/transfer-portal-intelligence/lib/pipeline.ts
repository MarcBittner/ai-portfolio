import { ALL_POSITIONS, CLASSES, SPORTS } from "./domain";

export const FEEDS = ["portal", "juco", "hs", "roster"] as const;
export type Feed = (typeof FEEDS)[number];
export const FEED_LABEL: Record<Feed, string> = {
  portal: "Portal entries",
  juco: "JUCO listings",
  hs: "High school prospects",
  roster: "School rosters",
};
export const FEED_CADENCE: Record<Feed, string> = { portal: "daily", juco: "every 2 days", hs: "weekly", roster: "daily" };
export const COVERAGE_FIELDS = ["first", "last", "sport", "position", "class", "height", "weight", "home_town", "previous_school", "agent"] as const;

export interface RawRow {
  row_id: string;
  first?: string | null;
  last?: string | null;
  sport?: string | null;
  position?: string | null;
  class?: string | null;
  height?: number | null;
  weight?: number | null;
  home_town?: string | null;
  previous_school?: string | null;
  agent?: string | null;
  listed_day?: number | null;
  [k: string]: unknown;
}

export interface RunCtx {
  feed: Feed;
  day: number;
  seen: Set<string>;
  knownSchools?: Set<string>;
}

export function validateRow(row: RawRow, ctx: RunCtx): string | null {
  if (!row.row_id) return "missing row id";
  if (ctx.seen.has(row.row_id)) return "duplicate row id in this run";
  ctx.seen.add(row.row_id);
  if (!row.last || !String(row.last).trim()) return "missing last name";
  if (!row.first || !String(row.first).trim()) return "missing first name";
  if (!row.sport || !(SPORTS as readonly string[]).includes(row.sport)) return "unknown sport";
  if (row.position && !ALL_POSITIONS.includes(row.position)) return "unknown position";
  if (ctx.feed !== "hs" && row.class && !(CLASSES as readonly string[]).includes(row.class)) return "unknown class";
  if (row.height != null && (row.height < 60 || row.height > 90)) return "height outside 60-90 in";
  if (row.weight != null && (row.weight < 120 || row.weight > 380)) return "weight outside 120-380 lb";
  if (row.listed_day != null && row.listed_day > ctx.day) return "listed date is in the future";
  return null;
}
