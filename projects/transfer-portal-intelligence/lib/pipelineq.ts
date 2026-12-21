import { q } from "./db";
import { COVERAGE_FIELDS, FEEDS, type Feed } from "./pipeline";
import { WITH_CUR } from "./queries";

export interface FeedSummary { feed: Feed; last_run: number | null; accepted: number; rejected: number; last_rows: number; lag: number | null }
export interface Run { feed: string; run_day: number; rows_in: number; accepted: number; rejected: number }
export interface Reject { feed: string; day: number; row_id: string; name: string; reason: string }
export interface ProviderCmp {
  total: number; matched: number; adds: number; dis_height: number; dis_position: number; dis_agent: number; fills_agent: number;
  samples: { name: string; sport: string; field: string; ours: string; theirs: string }[];
}

export async function feedSummary(day: number): Promise<FeedSummary[]> {
  const rows = await q<{ feed: string; last_run: number; accepted: number; rejected: number; last_rows: number }>(
    `SELECT feed, max(run_day)::int AS last_run, count(*) FILTER (WHERE accepted)::int AS accepted, count(*) FILTER (WHERE NOT accepted)::int AS rejected,
       count(*) FILTER (WHERE run_day = (SELECT max(run_day) FROM source_records s2 WHERE s2.feed = r.feed AND s2.run_day <= $1))::int AS last_rows
     FROM source_records r WHERE run_day <= $1 GROUP BY feed`,
    [day],
  );
  return FEEDS.map((f) => {
    const r = rows.find((x) => x.feed === f);
    return { feed: f, last_run: r?.last_run ?? null, accepted: r?.accepted ?? 0, rejected: r?.rejected ?? 0, last_rows: r?.last_rows ?? 0, lag: r ? day - r.last_run : null };
  });
}

export async function runs(day: number, limit = 16): Promise<Run[]> {
  return q<Run>(
    `SELECT feed, run_day, count(*)::int AS rows_in, count(*) FILTER (WHERE accepted)::int AS accepted, count(*) FILTER (WHERE NOT accepted)::int AS rejected
     FROM source_records WHERE run_day <= $1 GROUP BY feed, run_day ORDER BY run_day DESC, feed LIMIT ${limit}`,
    [day],
  );
}

export async function rejectReasons(day: number): Promise<{ reason: string; n: number }[]> {
  return q("SELECT reject_reason AS reason, count(*)::int AS n FROM source_records WHERE NOT accepted AND run_day <= $1 GROUP BY 1 ORDER BY n DESC", [day]);
}

export async function recentRejects(day: number): Promise<Reject[]> {
  return q<Reject>(
    `SELECT feed, day, fields->>'row_id' AS row_id, trim(COALESCE(fields->>'first', '') || ' ' || COALESCE(fields->>'last', '')) AS name, reject_reason AS reason
     FROM source_records WHERE NOT accepted AND run_day <= $1 ORDER BY run_day DESC, id DESC LIMIT 12`,
    [day],
  );
}

export async function coverage(day: number): Promise<{ feed: string; rows: number; pct: Record<string, number> }[]> {
  const cols = COVERAGE_FIELDS.map((f) => `round(100.0 * count(*) FILTER (WHERE COALESCE(fields->>'${f}', '') <> '') / NULLIF(count(*), 0))::int AS ${f}`).join(", ");
  const rows = await q<Record<string, number | string>>(`SELECT feed, count(*)::int AS rows, ${cols} FROM source_records WHERE accepted AND run_day <= $1 GROUP BY feed ORDER BY feed`, [day]);
  return rows.map((r) => ({ feed: String(r.feed), rows: Number(r.rows), pct: Object.fromEntries(COVERAGE_FIELDS.map((f) => [f, Number(r[f] ?? 0)])) }));
}

export async function providerCompare(vid: string, day: number): Promise<ProviderCmp> {
  const base = `${WITH_CUR}, m AS (
    SELECT pr.first, pr.last, pr.sport, pr.position AS t_pos, pr.height AS t_h, pr.agent AS t_agent, p.id AS pid, p.position AS o_pos, p.height AS o_h, p.agent AS o_agent
    FROM provider_records pr LEFT JOIN p ON lower(p.first) = lower(pr.first) AND lower(p.last) = lower(pr.last) AND p.sport = pr.sport)`;
  const [sum] = await q<Omit<ProviderCmp, "samples">>(
    `${base} SELECT count(*)::int AS total, count(pid)::int AS matched, count(*) FILTER (WHERE pid IS NULL)::int AS adds,
       count(*) FILTER (WHERE pid IS NOT NULL AND t_h IS NOT NULL AND t_h <> o_h)::int AS dis_height,
       count(*) FILTER (WHERE pid IS NOT NULL AND t_pos IS NOT NULL AND t_pos <> o_pos)::int AS dis_position,
       count(*) FILTER (WHERE pid IS NOT NULL AND t_agent IS NOT NULL AND o_agent IS NOT NULL AND t_agent <> o_agent)::int AS dis_agent,
       count(*) FILTER (WHERE pid IS NOT NULL AND t_agent IS NOT NULL AND o_agent IS NULL)::int AS fills_agent FROM m`,
    [vid, day],
  );
  const samples = await q<{ name: string; sport: string; field: string; ours: string; theirs: string }>(
    `${base} SELECT first || ' ' || last AS name, sport, f.field, f.ours, f.theirs FROM m,
       LATERAL (VALUES ('height', o_h::text, t_h::text, pid IS NOT NULL AND t_h IS NOT NULL AND t_h <> o_h),
                       ('position', o_pos, t_pos, pid IS NOT NULL AND t_pos IS NOT NULL AND t_pos <> o_pos),
                       ('agent', o_agent, t_agent, pid IS NOT NULL AND t_agent IS NOT NULL AND o_agent IS NOT NULL AND t_agent <> o_agent)) AS f(field, ours, theirs, bad)
     WHERE f.bad ORDER BY last, first LIMIT 14`,
    [vid, day],
  );
  return { ...sum, samples };
}
