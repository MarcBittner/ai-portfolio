import roles from "../data/roles.json" with { type: "json" };
import { refusedBy, type UsageRow } from "./evidence.ts";
import type { Grant, Pair } from "./grants.ts";

export interface Stopped { key: string; role: string; refused: Pair; operation: string; calls: number }

/** The keys that would have had at least one refused call with the role their name suggests, with the first one refused. */
export function stoppedBy(rows: UsageRow[]): Stopped[] {
  const grants = roles.roles as unknown as Record<string, Grant[]>, role = roles.keys as Record<string, string>, out = new Map<string, Stopped & { hour: number }>();
  for (const r of rows) {
    const name = role[r.key], refused = name ? refusedBy(grants[name]!, r.shape.pairs) : [];
    if (!name || !refused.length) continue;
    const known = out.get(r.key), calls = (known?.calls ?? 0) + r.calls;
    out.set(r.key, known && known.hour <= r.hour ? { ...known, calls } : { key: r.key, role: name, refused: refused[0]!, operation: r.shape.operation, calls, hour: r.hour });
  }
  return [...out.values()].map(({ hour: _, ...s }) => s).sort((a, b) => a.key.localeCompare(b.key));
}
export const brokenBy = (rows: UsageRow[]) => stoppedBy(rows).map((s) => s.key);
