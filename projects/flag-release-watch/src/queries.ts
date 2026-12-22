import type { Dialect } from "./dialects";

// Values are inlined so one string runs on every engine; these two checks are what keeps that safe.
function key(flag: string): string {
  if (!/^[a-z0-9-]{1,60}$/.test(flag)) throw new RangeError("bad flag key");
  return `'${flag}'`;
}
function int(n: number): number {
  if (!Number.isSafeInteger(n)) throw new RangeError("bad timestamp");
  return n;
}

export function healthSql(d: Dialect, flag: string, sinceMs: number): string {
  return `WITH per_user AS (
  SELECT variation, user_id,
    MAX(CASE WHEN name = 'feature_used' THEN 1 ELSE 0 END) AS used,
    MAX(CASE WHEN name = 'error' THEN 1 ELSE 0 END) AS errored,
    MAX(CASE WHEN name = 'purchase' THEN 1 ELSE 0 END) AS bought
  FROM ${d.table}
  WHERE flag_key = ${key(flag)} AND ts >= ${int(sinceMs)}
  GROUP BY variation, user_id
)
SELECT variation,
  COUNT(*) AS users,
  ${d.countIf("used = 1")} AS used,
  ${d.countIf("errored = 1")} AS errored,
  ${d.countIf("bought = 1")} AS buyers,
  ${d.ratio(d.countIf("errored = 1"), "COUNT(*)")} AS error_rate
FROM per_user
GROUP BY variation
ORDER BY variation`;
}

export function p95Sql(d: Dialect, flag: string, sinceMs: number): string {
  return d.p95(`FROM ${d.table}\nWHERE flag_key = ${key(flag)} AND name = 'latency_ms' AND ts >= ${int(sinceMs)}`);
}

export function seriesSql(d: Dialect, flag: string, sinceMs: number, bucketMs: number): string {
  return `SELECT variation,
  ${d.intDiv(`ts - ${int(sinceMs)}`, int(bucketMs))} AS bucket,
  ${d.ratio(d.countIf("name = 'error'"), d.countIf("name = 'exposure'"))} AS error_rate
FROM ${d.table}
WHERE flag_key = ${key(flag)} AND ts >= ${int(sinceMs)}
GROUP BY 1, 2
ORDER BY 1, 2`;
}
