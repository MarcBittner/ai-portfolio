import { rows as rpcRows, rpc } from "./db";
import { COVERAGE_FIELDS, FEEDS, type Feed } from "./pipeline";

export interface FeedSummary { feed: Feed; last_run: number | null; accepted: number; rejected: number; last_rows: number; lag: number | null }
export interface Run { feed: string; run_day: number; rows_in: number; accepted: number; rejected: number }
export interface Reject { feed: string; day: number; row_id: string; name: string; reason: string }
export interface ProviderCmp {
  total: number; matched: number; adds: number; dis_height: number; dis_position: number; dis_agent: number; fills_agent: number;
  samples: { name: string; sport: string; field: string; ours: string; theirs: string }[];
}

export async function feedSummary(day: number): Promise<FeedSummary[]> {
  const rows = await rpcRows<{ feed: string; last_run: number; accepted: number; rejected: number; last_rows: number }>("tpi_feed_summary", { p_day: day });
  return FEEDS.map((f) => {
    const r = rows.find((x) => x.feed === f);
    return { feed: f, last_run: r?.last_run ?? null, accepted: r?.accepted ?? 0, rejected: r?.rejected ?? 0, last_rows: r?.last_rows ?? 0, lag: r ? day - r.last_run : null };
  });
}

export async function runs(day: number, limit = 16): Promise<Run[]> {
  return rpcRows<Run>("tpi_runs", { p_day: day, p_limit: limit });
}

export async function rejectReasons(day: number): Promise<{ reason: string; n: number }[]> {
  return rpcRows("tpi_reject_reasons", { p_day: day });
}

export async function recentRejects(day: number): Promise<Reject[]> {
  return rpcRows<Reject>("tpi_recent_rejects", { p_day: day });
}

export async function coverage(day: number): Promise<{ feed: string; rows: number; pct: Record<string, number> }[]> {
  const rows = await rpcRows<Record<string, number | string>>("tpi_coverage", { p_day: day });
  return rows.map((r) => ({ feed: String(r.feed), rows: Number(r.rows), pct: Object.fromEntries(COVERAGE_FIELDS.map((f) => [f, Number(r[f] ?? 0)])) }));
}

export async function providerCompare(_vid: string, day: number): Promise<ProviderCmp> {
  const r = await rpc<{ sum: Omit<ProviderCmp, "samples">; samples: ProviderCmp["samples"] }>("tpi_provider", { p_day: day });
  return { ...r.sum, samples: r.samples };
}
