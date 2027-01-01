import { readFileSync } from "node:fs";
import type pg from "pg";
import { messageTopics } from "./extract.ts";
import type { Case, Kind, Policy, Row } from "./types.ts";

const SQL = readFileSync(new URL("./recall.sql", import.meta.url), "utf8");
export const KINDS: Record<Policy["write"], Kind[]> = {
  goals: ["goal", "promise"],
  facts: ["goal", "promise", "fact", "health"],
  limits: ["goal", "promise", "fact", "health", "limit"],
};
export type Db = Pick<pg.Pool | pg.PoolClient, "query">;
export type Asked = Pick<Case, "id" | "asked" | "message" | "labels"> & { memberKey: string };

/** One query for all cases. `withCause` runs it as if the line behind each ban had been written down. */
export async function recall(db: Db, cases: Asked[], policy: Policy, withCause = false): Promise<Map<string, Row[]>> {
  const q = cases.map((c) => ({
    id: c.id, member: c.memberKey, asked: c.asked, message: c.message, topics: messageTopics(c.message),
    forced: withCause ? c.labels.flatMap((l) => l.because ?? []) : [],
  }));
  const { rows } = await db.query(SQL, [JSON.stringify(q), KINDS[policy.write], policy.update, policy.fadeDays]);
  const out = new Map<string, Row[]>(cases.map((c) => [c.id, []]));
  for (const r of rows) {
    out.get(r.case_id)!.push({
      caseId: r.case_id, lineId: r.id, text: r.text, saidOn: r.said_on, seq: r.seq, kind: r.kind, topic: r.topic, changes: r.changes,
      kept: r.kept, closedBy: r.closed_by, limitedBy: r.limited_by, matched: r.matched, words: r.words, sameTopic: r.same_topic,
      score: r.score, tokens: r.tokens,
    });
  }
  return out;
}
