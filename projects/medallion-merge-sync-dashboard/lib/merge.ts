export type MergeResult = { inserted: number; updated: number; skipped: number };

export function mergeInto<T extends { updated_at: string }>(
  target: Map<string, T>,
  rows: T[],
  key: (row: T) => string,
  shouldUpdate: (incoming: T, current: T) => boolean = (a, b) => a.updated_at > b.updated_at && JSON.stringify(a) !== JSON.stringify(b),
): MergeResult {
  const latest = new Map<string, T>();
  for (const row of rows) {
    const k = key(row);
    const seen = latest.get(k);
    if (!seen || row.updated_at > seen.updated_at) latest.set(k, row);
  }
  const res: MergeResult = { inserted: 0, updated: 0, skipped: 0 };
  for (const [k, row] of latest) {
    const cur = target.get(k);
    if (!cur) {
      target.set(k, row);
      res.inserted++;
    } else if (shouldUpdate(row, cur)) {
      target.set(k, row);
      res.updated++;
    } else res.skipped++;
  }
  return res;
}

export function mergeSql(table: string, source: string, keyCols: string[], cols: string[]): string {
  const on = keyCols.map((c) => `T.${c} = S.${c}`).join(" AND ");
  const set = cols.filter((c) => !keyCols.includes(c)).map((c) => `${c} = S.${c}`).join(",\n    ");
  return `MERGE \`analytics.${table}\` T
USING (
  SELECT * EXCEPT (rn) FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY ${keyCols.join(", ")} ORDER BY updated_at DESC) AS rn
    FROM \`analytics.${source}\`
  ) WHERE rn = 1
) S
ON ${on}
WHEN MATCHED AND S.updated_at > T.updated_at THEN UPDATE SET
    ${set}
WHEN NOT MATCHED THEN INSERT (${cols.join(", ")})
  VALUES (${cols.map((c) => `S.${c}`).join(", ")});`;
}
