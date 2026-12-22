export interface Dialect {
  id: string;
  label: string;
  table: string;
  /** Share of rows; integer division would silently give 0. */
  ratio(numerator: string, denominator: string): string;
  intDiv(a: string, b: number): string;
  countIf(condition: string): string;
  p95(fromWhere: string): string;
  quirks: string[];
}

const castRatio = (type: string) => (n: string, d: string) => `CAST(${n} AS ${type}) / NULLIF(${d}, 0)`;
const sumCase = (c: string) => `SUM(CASE WHEN ${c} THEN 1 ELSE 0 END)`;

const p95With = (agg: string) => (fromWhere: string) =>
  `SELECT variation, ${agg} AS p95\n${fromWhere}\nGROUP BY variation`;

export const DIALECTS: Dialect[] = [
  {
    id: "sqlite",
    label: "SQLite (runs here)",
    table: "events",
    ratio: castRatio("REAL"),
    intDiv: (a, b) => `(${a}) / ${b}`,
    countIf: sumCase,
    p95: (fromWhere) =>
      `SELECT variation, MIN(value) AS p95\nFROM (\n  SELECT variation, value,\n    CUME_DIST() OVER (PARTITION BY variation ORDER BY value) AS dist\n  ${fromWhere.replace(/\n/g, "\n  ")}\n) ranked\nWHERE dist >= 0.95\nGROUP BY variation`,
    quirks: ["No percentile function: rank with CUME_DIST and take the first value at or above 0.95.", "Integer / integer is an integer."],
  },
  {
    id: "postgres",
    label: "Postgres",
    table: "events",
    ratio: castRatio("DOUBLE PRECISION"),
    intDiv: (a, b) => `(${a}) / ${b}`,
    countIf: (c) => `COUNT(*) FILTER (WHERE ${c})`,
    p95: p95With("PERCENTILE_DISC(0.95) WITHIN GROUP (ORDER BY value)"),
    quirks: ["Integer / integer is an integer, so a share needs a cast.", "COUNT(*) is a bigint, which node-postgres returns as a string."],
  },
  {
    id: "bigquery",
    label: "BigQuery",
    table: "`analytics.events`",
    ratio: (n, d) => `SAFE_DIVIDE(${n}, ${d})`,
    intDiv: (a, b) => `DIV(${a}, ${b})`,
    countIf: (c) => `COUNTIF(${c})`,
    p95: p95With("APPROX_QUANTILES(value, 100)[OFFSET(95)]"),
    quirks: ["/ always returns a float; whole-number buckets need DIV().", "Percentiles are approximate and come back as an array."],
  },
  {
    id: "snowflake",
    label: "Snowflake",
    table: "analytics.events",
    ratio: (n, d) => `DIV0NULL(${n}, ${d})`,
    intDiv: (a, b) => `FLOOR((${a}) / ${b})`,
    countIf: (c) => `COUNT_IF(${c})`,
    p95: p95With("APPROX_PERCENTILE(value, 0.95)"),
    quirks: ["/ returns a decimal, so buckets need FLOOR().", "Unquoted column names come back in upper case."],
  },
  {
    id: "presto",
    label: "PrestoDB",
    table: "analytics.events",
    ratio: castRatio("DOUBLE"),
    intDiv: (a, b) => `(${a}) / ${b}`,
    countIf: (c) => `COUNT_IF(${c})`,
    p95: p95With("APPROX_PERCENTILE(value, 0.95)"),
    quirks: ["Integer / integer is an integer, so a share needs a cast.", "Percentiles are approximate."],
  },
  {
    id: "clickhouse",
    label: "ClickHouse",
    table: "analytics.events",
    ratio: (n, d) => `${n} / nullIf(${d}, 0)`,
    intDiv: (a, b) => `intDiv(${a}, ${b})`,
    countIf: (c) => `countIf(${c})`,
    p95: p95With("quantileExact(0.95)(value)"),
    quirks: ["Function names are case sensitive (countIf, intDiv).", "Plain quantile() samples; quantileExact() does not."],
  },
  {
    id: "mysql",
    label: "MySQL",
    table: "events",
    ratio: (n, d) => `${n} / NULLIF(${d}, 0)`,
    intDiv: (a, b) => `(${a}) DIV ${b}`,
    countIf: sumCase,
    p95: (fromWhere) =>
      `SELECT variation, MIN(value) AS p95\nFROM (\n  SELECT variation, value,\n    CUME_DIST() OVER (PARTITION BY variation ORDER BY value) AS dist\n  ${fromWhere.replace(/\n/g, "\n  ")}\n) ranked\nWHERE dist >= 0.95\nGROUP BY variation`,
    quirks: ["No percentile aggregate: rank with CUME_DIST.", "/ returns a decimal; whole-number buckets need DIV."],
  },
];

export function dialect(id: string): Dialect {
  const d = DIALECTS.find((x) => x.id === id);
  if (!d) throw new RangeError(`unknown dialect ${id}`);
  return d;
}
