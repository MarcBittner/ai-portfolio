import { splitSql } from "./core/sql.ts";
import type { Proposal } from "./core/rewrite.ts";
import type { Bundle } from "./core/types.ts";

/** Table definitions without the rows: rows are not needed to write the migration, so they are not sent. */
export const definitionsOnly = (schema: string): string =>
  splitSql(schema).filter((s) => /^(create|alter)\b/i.test(s.sql)).map((s) => `${s.sql};`).join("\n");

export async function askModel(b: Bundle): Promise<{ proposal: Proposal; label: string } | { reason: string }> {
  try {
    const r = await fetch("/api/rewrite", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        tables: definitionsOnly(b.schema), migrations: b.migrations,
        running_queries: b.runningQueries, candidate_queries: b.candidateQueries,
      }),
      signal: AbortSignal.timeout(50_000),
    });
    if (r.status === 422) return { reason: "the migration is too long to send to a model" };
    const d = await r.json();
    if (d.source === "model") return { proposal: { expand: d.expand, contract: d.contract }, label: d.label };
    return { reason: d.reason ?? "the server gave no answer" };
  } catch {
    return { reason: "the server did not answer" };
  }
}
