const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Columns of the returned rows, ids last: what a stranger can read about a person comes first, also on a narrow screen. */
export function readable(rows: Record<string, string | null>[]): string[] {
  const names = Object.keys(rows[0] ?? {});
  const isId = (n: string) => rows.some((r) => UUID.test(r[n] ?? ""));
  return [...names.filter((n) => !isId(n)), ...names.filter(isId)];
}
