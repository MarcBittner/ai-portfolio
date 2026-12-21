import { rows as rpcRows, rpc, sb } from "./db";
import { cardsByIds, ok, type AthleteCard } from "./queries";

export interface ReviewCand { athlete_id: string; score: number; reasons: string[]; card?: AthleteCard }
export interface ReviewItem {
  record_id: string; day: number; fields: Record<string, unknown>; candidates: ReviewCand[];
  verdict: string | null; decided_athlete: string | null; dest_name: string | null;
}

export async function reviewQueue(_vid: string, day: number): Promise<ReviewItem[]> {
  const rows = await rpcRows<Omit<ReviewItem, "dest_name"> & { dest_name: string | null }>("tpi_review_queue", { p_day: day });
  const ids = Array.from(new Set(rows.flatMap((r) => r.candidates.map((c) => c.athlete_id))));
  const cards = await cardsByIds(day, ids);
  const by = new Map(cards.map((c) => [c.id, c]));
  return rows.map((r) => ({ ...r, candidates: r.candidates.map((c) => ({ ...c, card: by.get(c.athlete_id) })) }));
}

export interface Accuracy {
  arrivals: number; should_link: number; rule_links: number; rule_correct: number; appr_links: number; appr_correct: number;
  queued: number; decided: number; trap_cases: number; trap_wrong: number; unlinked_not_in_portal: number;
}

export async function accuracy(_vid: string, day: number): Promise<Accuracy> {
  return rpc<Accuracy>("tpi_accuracy", { p_day: day });
}

export const pct = (n: number, d: number) => (d ? `${Math.round((1000 * n) / d) / 10}%` : "n/a");

export async function decide(vid: string, day: number, recordId: string, athleteId: string | null): Promise<string | null> {
  const c = await sb();
  const items = await c.from("review_items").select("candidates").eq("record_id", recordId).then(ok<{ candidates: { athlete_id: string }[] }>);
  const rec = await c.from("source_records").select("day").eq("id", recordId).then(ok<{ day: number }>);
  if (!items.length || !rec.length || rec[0].day > day) return "unknown review item";
  if (athleteId !== null && !items[0].candidates.some((x) => x.athlete_id === athleteId)) return "athlete is not a candidate for this item";
  const n = await c.from("decisions").select("record_id", { count: "exact", head: true }).eq("visitor", vid);
  if ((n.count ?? 0) >= 400) return "decision limit reached; use Reset";
  const w = await c.from("decisions").upsert({ visitor: vid, record_id: recordId, verdict: athleteId ? "merge" : "no_match", athlete_id: athleteId }, { onConflict: "visitor,record_id" });
  if (w.error) throw new Error(w.error.message);
  return null;
}

export async function undo(vid: string, recordId: string) {
  const r = await (await sb()).from("decisions").delete().eq("visitor", vid).eq("record_id", recordId);
  if (r.error) throw new Error(r.error.message);
}
