import roles from "../data/roles.json" with { type: "json" };
import { refusedBy, type UsageRow } from "./evidence.ts";
import type { Grant } from "./grants.ts";

/** The keys that would have had at least one refused call with the role their name suggests. */
export function brokenBy(rows: UsageRow[]): string[] {
  const grants = roles.roles as unknown as Record<string, Grant[]>, role = roles.keys as Record<string, string>;
  return [...new Set(rows.filter((r) => role[r.key] && refusedBy(grants[role[r.key]!]!, r.shape.pairs).length > 0).map((r) => r.key))].sort();
}
