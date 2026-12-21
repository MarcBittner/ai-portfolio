import { q } from "./db";
import { WITH_CUR, type AthleteCard } from "./queries";

export interface ReviewCand { athlete_id: string; score: number; reasons: string[]; card?: AthleteCard }
export interface ReviewItem {
  record_id: string; day: number; fields: Record<string, unknown>; candidates: ReviewCand[];
  verdict: string | null; decided_athlete: string | null; dest_name: string | null;
}

export async function reviewQueue(vid: string, day: number): Promise<ReviewItem[]> {
  const rows = await q<Omit<ReviewItem, "dest_name"> & { dest_name: string | null }>(
    `SELECT i.record_id, r.day, r.fields, i.candidates, d.verdict, d.athlete_id AS decided_athlete, s.name AS dest_name
     FROM review_items i JOIN source_records r ON r.id = i.record_id
     LEFT JOIN decisions d ON d.visitor = $1 AND d.record_id = i.record_id
     LEFT JOIN schools s ON s.id = r.fields->>'school_id'
     WHERE r.day <= $2 ORDER BY (d.verdict IS NOT NULL), r.day DESC, i.record_id`,
    [vid, day],
  );
  const ids = Array.from(new Set(rows.flatMap((r) => r.candidates.map((c) => c.athlete_id))));
  const cards = ids.length ? await q<AthleteCard>(`${WITH_CUR} SELECT p.* FROM p WHERE p.id = ANY($3::text[])`, [vid, day, ids]) : [];
  const by = new Map(cards.map((c) => [c.id, c]));
  return rows.map((r) => ({ ...r, candidates: r.candidates.map((c) => ({ ...c, card: by.get(c.athlete_id) })) }));
}

export interface Accuracy {
  arrivals: number; should_link: number; rule_links: number; rule_correct: number; appr_links: number; appr_correct: number;
  queued: number; decided: number; trap_cases: number; trap_wrong: number; unlinked_not_in_portal: number;
}

export async function accuracy(vid: string, day: number): Promise<Accuracy> {
  const rows = await q<Accuracy>(
    `WITH ar AS (
       SELECT r.id, t.athlete_id AS truth, t.trap FROM source_records r JOIN truth_key t ON t.record_id = r.id
       WHERE r.feed = 'roster' AND r.athlete_id IS NULL AND r.accepted AND r.day <= $2
     ), got AS (
       SELECT ar.id, l.athlete_id AS g, ar.truth, ar.trap, 'rule' AS m FROM ar JOIN links l ON l.record_id = ar.id
       UNION ALL
       SELECT ar.id, d.athlete_id, ar.truth, ar.trap, 'appr' FROM ar JOIN decisions d ON d.record_id = ar.id AND d.visitor = $1 AND d.verdict = 'merge'
     )
     SELECT
       (SELECT count(*)::int FROM ar) AS arrivals,
       (SELECT count(*)::int FROM ar WHERE truth IS NOT NULL) AS should_link,
       (SELECT count(*)::int FROM got WHERE m = 'rule') AS rule_links,
       (SELECT count(*)::int FROM got WHERE m = 'rule' AND g = truth) AS rule_correct,
       (SELECT count(*)::int FROM got WHERE m = 'appr') AS appr_links,
       (SELECT count(*)::int FROM got WHERE m = 'appr' AND g = truth) AS appr_correct,
       (SELECT count(*)::int FROM review_items i JOIN ar ON ar.id = i.record_id) AS queued,
       (SELECT count(*)::int FROM decisions d JOIN ar ON ar.id = d.record_id WHERE d.visitor = $1) AS decided,
       (SELECT count(*)::int FROM ar WHERE trap IN ('brother','other_sport','namesake')) AS trap_cases,
       (SELECT count(*)::int FROM got WHERE trap IN ('brother','other_sport','namesake') AND g <> truth) AS trap_wrong,
       (SELECT count(*)::int FROM ar WHERE truth IS NULL AND id NOT IN (SELECT id FROM got)) AS unlinked_not_in_portal`,
    [vid, day],
  );
  return rows[0];
}

export const pct = (n: number, d: number) => (d ? `${Math.round((1000 * n) / d) / 10}%` : "n/a");

export async function decide(vid: string, day: number, recordId: string, athleteId: string | null): Promise<string | null> {
  const items = await q<{ candidates: { athlete_id: string }[]; day: number }>(
    "SELECT i.candidates, r.day FROM review_items i JOIN source_records r ON r.id = i.record_id WHERE i.record_id = $1",
    [recordId],
  );
  if (!items.length || items[0].day > day) return "unknown review item";
  if (athleteId !== null && !items[0].candidates.some((c) => c.athlete_id === athleteId)) return "athlete is not a candidate for this item";
  const n = (await q<{ n: number }>("SELECT count(*)::int AS n FROM decisions WHERE visitor = $1", [vid]))[0].n;
  if (n >= 400) return "decision limit reached; use Reset";
  await q(
    "INSERT INTO decisions (visitor, record_id, verdict, athlete_id) VALUES ($1, $2, $3, $4) ON CONFLICT (visitor, record_id) DO UPDATE SET verdict = EXCLUDED.verdict, athlete_id = EXCLUDED.athlete_id",
    [vid, recordId, athleteId ? "merge" : "no_match", athleteId],
  );
  return null;
}

export async function undo(vid: string, recordId: string) {
  await q("DELETE FROM decisions WHERE visitor = $1 AND record_id = $2", [vid, recordId]);
}
