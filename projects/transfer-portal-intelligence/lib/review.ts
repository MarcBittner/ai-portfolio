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

export type Match = "agrees" | "close" | "differs" | "unlisted";
export interface CompareRow { label: string; listing: string; cells: { value: string; match: Match }[] }

const CLASS_NAME: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };
const YEAR: Record<string, number> = { FR: 1, SO: 2, JR: 3, SR: 4, GR: 5 };
const ft = (n: number) => `${Math.floor(n / 12)}'${n % 12}"`;
const norm = (s: string) => s.toLowerCase().replace(/[^a-z]/g, "");

/** The listing beside each candidate, field by field. */
export function compare(item: ReviewItem): CompareRow[] {
  const f = item.fields as Record<string, string | number | null>;
  const cards = item.candidates.map((c) => c.card);
  const row = (label: string, listing: unknown, value: (c: AthleteCard) => string, match: (c: AthleteCard) => Match): CompareRow => ({
    label, listing: listing ? String(listing) : "Not listed",
    cells: cards.map((c) => (c ? { value: value(c) || "Unknown", match: listing ? match(c) : "unlisted" } : { value: "Unknown", match: "unlisted" })),
  });
  const first = String(f.first ?? ""), initial = /^\w\.?$/.test(first);
  return [
    row("First name", first, (c) => c.first, (c) => (norm(c.first) === norm(first) ? "agrees" : norm(c.first).startsWith(norm(first).slice(0, initial ? 1 : 3)) ? "close" : "differs")),
    row("Last name", f.last, (c) => c.last, (c) => (norm(c.last) === norm(String(f.last)) ? "agrees" : "close")),
    row("Position", f.position, (c) => c.position, (c) => (c.position === f.position ? "agrees" : "differs")),
    row("Class", f.class && (CLASS_NAME[String(f.class)] ?? f.class), (c) => CLASS_NAME[c.cls] ?? c.cls, (c) => (c.cls === f.class ? "agrees" : (YEAR[String(f.class)] ?? 0) - (YEAR[c.cls] ?? 0) === 1 ? "close" : "differs")),
    row("Height", f.height && ft(Number(f.height)), (c) => ft(c.height), (c) => (c.height === Number(f.height) ? "agrees" : Math.abs(c.height - Number(f.height)) <= 2 ? "close" : "differs")),
    row("Home", f.home_town ?? f.home_state, (c) => c.home_town, (c) => (f.home_town ? (norm(c.home_town).startsWith(norm(String(f.home_town))) ? "agrees" : "differs") : c.home_state === f.home_state ? "agrees" : "differs")),
    row("School before", f.previous_school, (c) => c.origin_name ?? c.juco_school ?? "", (c) => (norm(c.origin_name ?? c.juco_school ?? "") === norm(String(f.previous_school)) ? "agrees" : "differs")),
  ];
}

/** Why the rules leave this one to a person, in words. */
export function whyRefused(item: ReviewItem): string[] {
  const f = item.fields as Record<string, string | number | null>;
  const out: string[] = [];
  const [a, b] = [...item.candidates].sort((x, y) => y.score - x.score);
  const first = String(f.first ?? "");
  if (b && a.score - b.score < 0.15) out.push(`${item.candidates.length === 2 ? "Two players in the portal" : `${item.candidates.length} players in the portal`} fit about equally well.`);
  if (/^\w\.?$/.test(first)) out.push(`The listing gives only the initial "${first.replace(/\.?$/, ".")}", which is not enough to pick a name.`);
  if (!f.previous_school) out.push("The listing does not say which school he came from.");
  if (!out.length) out.push(a && a.score < 0.7 ? "Too little agrees to link it without a person." : "Something in the listing does not quite agree.");
  out.push("A wrong link would put false facts on a player's page, so the rules link nothing.");
  return out;
}
