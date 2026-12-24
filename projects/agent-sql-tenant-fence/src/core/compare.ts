import { failed, type Lane, type Rows } from "./ports.ts";

export type Proof = { verdict: "same" | "different" | "undecided"; detail: string };

const key = (row: (string | null)[]) => JSON.stringify(row);

/** Marks each row of `rows` that has no partner in `own`. Repeated rows are paired one to one. */
export function foreignRows(rows: Rows, own: Rows): boolean[] {
  const left = new Map<string, number>();
  for (const r of own.rows) left.set(key(r), (left.get(key(r)) ?? 0) + 1);
  return rows.rows.map((r) => {
    const n = left.get(key(r)) ?? 0;
    if (n) left.set(key(r), n - 1);
    return n === 0;
  });
}

export function compare(fenced: Lane, twin: Lane, tieDependent: boolean, customer: string): Proof {
  if (failed(fenced) || failed(twin)) {
    if (failed(fenced) && failed(twin) && fenced.code === twin.code) return { verdict: "same", detail: "Both runs stopped with the same error." };
    const codes = [fenced, twin].map((l) => (failed(l) ? l.code : "none"));
    const limits = codes.some((c) => ["57014", "TOOBIG", "53200", "53400", "COST"].includes(c));
    return limits
      ? { verdict: "undecided", detail: "One of the two runs hit a limit, so there is nothing to compare." }
      : { verdict: "different", detail: "Only one of the two runs failed, so other customers' rows changed the outcome." };
  }
  const extra = foreignRows(fenced, twin).filter(Boolean).length;
  const missing = foreignRows(twin, fenced).filter(Boolean).length;
  if (!extra && !missing && !fenced.more && !twin.more)
    return { verdict: "same", detail: `${twin.rows.length} ${twin.rows.length === 1 ? "row" : "rows"}, identical to a database that holds only ${customer}.` };
  if (tieDependent) return { verdict: "undecided", detail: "Ties decide which rows this query picks, so two correct runs can differ. Add a unique column to ORDER BY." };
  if (fenced.more || twin.more) return { verdict: "undecided", detail: "Too many rows to compare them all." };
  const what = extra && missing ? `${Math.max(extra, missing)} rows differ` : extra ? `${extra} rows too many` : `${missing} rows missing`;
  return { verdict: "different", detail: `${what}, compared with a database that holds only ${customer}.` };
}
