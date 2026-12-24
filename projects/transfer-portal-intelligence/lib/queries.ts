import { rpc, rows as rpcRows, sb } from "./db";
import { validateFilters, type Filters } from "./filters";

export interface AthleteCard {
  id: string; first: string; last: string; sport: string; position: string; cls: string; elig_left: number; height: number; weight: number;
  home_town: string; home_state: string; status: string; cur_name: string | null; origin_name: string | null; juco_school: string | null;
  agent: string | null; stat_label: string; stat_value: number; prod: string; entry_day: number | null; commit_day: number | null; conf_id: string | null;
  link_method: string | null; total?: number;
}

export const PAGE = 25;

export function pageOf(asked: string, total: number): number {
  const n = /^\d+$/.test(asked) ? Number(asked) : 1;
  return Math.min(Math.max(1, n), Math.max(1, Math.ceil(total / PAGE)));
}

export function ok<T>(r: { data: unknown; error: { message: string } | null }): T[] {
  if (r.error) throw new Error(r.error.message);
  return (r.data ?? []) as T[];
}

export async function searchAthletes(_vid: string, day: number, f: Filters, page = 1): Promise<{ rows: AthleteCard[]; total: number }> {
  const off = Math.max(0, (page - 1) * PAGE);
  const rows = await rpcRows<AthleteCard>("tpi_search", { p_day: day, f, p_page: Math.max(1, page), p_size: PAGE });
  if (!rows.length && off > 0) return { rows: [], total: await countAthletes(_vid, day, f) };
  return { rows, total: rows[0]?.total ?? 0 };
}

export async function countAthletes(_vid: string, day: number, f: Filters): Promise<number> {
  return Number(await rpc<number>("tpi_count", { p_day: day, f }));
}

export async function memberIds(_vid: string, day: number, f: Filters): Promise<string[]> {
  return (await rpc<string[]>("tpi_members", { p_day: day, f })) ?? [];
}

export async function cardsByIds(day: number, ids: string[]): Promise<AthleteCard[]> {
  if (!ids.length) return [];
  return rpcRows<AthleteCard>("tpi_cards", { p_day: day, p_ids: ids });
}

export async function athleteCard(_vid: string, day: number, id: string): Promise<AthleteCard | null> {
  return (await cardsByIds(day, [id]))[0] ?? null;
}

export function filtersFromParams(sp: Record<string, string | string[] | undefined>) {
  const raw: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(sp)) if (!["page", "list", "ask", "via", "unk", "asked", "note"].includes(k)) raw[k] = Array.isArray(v) ? v.join(",") : v;
  return validateFilters(raw);
}

export interface FeedEvent {
  kind: "entered" | "committed" | "withdrew" | "agent_signed" | "agent_left";
  day: number; athlete_id: string; first: string; last: string; sport: string; position: string; cls: string;
  from_name: string | null; to_name: string | null; agent: string | null; method: string | null; from_id: string | null; to_id: string | null;
}

export async function feedEvents(_vid: string, day: number, all: boolean, teams: string[], athleteIds: string[], limit = 60): Promise<FeedEvent[]> {
  return rpcRows<FeedEvent>("tpi_feed", { p_day: day, p_all: all, p_teams: teams.length ? teams : null, p_aths: athleteIds && athleteIds.length ? athleteIds : null, p_limit: limit });
}

export interface FieldSource { feed: string; day: number; value: string }
export interface ProfileField { field: string; platform: string; sources: FieldSource[]; conflict: boolean }
export interface TimelineItem { day: number; text: string }
export interface Profile {
  card: AthleteCard;
  fields: ProfileField[];
  timeline: TimelineItem[];
  stats: { season: number; source: string; games: number; stat_label: string; stat_value: number }[];
  note: { status: string | null; note: string | null } | null;
  hs_school: string;
  redshirt: boolean;
}

const FIELD_ORDER: [string, string][] = [["position", "Position"], ["class", "Class"], ["height", "Height"], ["weight", "Weight"], ["home_town", "Home town"], ["previous_school", "Previous school"], ["agent", "Agent"]];
// A model sometimes writes the id of a row; the reader only knows the name.
export const withNames = (text: string, people: { id: string; first: string; last: string }[]) => people.reduce((t, p) => t.replace(new RegExp(`\\b${p.id}\\b`, "g"), `${p.first} ${p.last}`), text);
export const inches = (n: number) => `${Math.floor(n / 12)}'${n % 12}"`;

const FEED_NAME: Record<string, string> = { roster: "Roster feed", portal: "Portal feed", juco: "JUCO feed", hs: "High school feed" };
const TRUST = Object.values(FEED_NAME);

export function pickSource(sources: FieldSource[]): FieldSource | undefined {
  return sources.reduce<FieldSource | undefined>((best, s) => {
    const d = best ? TRUST.indexOf(s.feed) - TRUST.indexOf(best.feed) : -1;
    return d < 0 || (d === 0 && s.day >= best!.day) ? s : best;
  }, undefined);
}

export interface SourceRecord { feed: string; day: number; fields: Record<string, unknown>; record_id: string; arrival: boolean }

export function fieldRows(card: AthleteCard, recs: SourceRecord[], evs: { day: number; type: string; agent: string | null }[]): ProfileField[] {
  const onFile: Record<string, string> = {
    position: card.position, class: card.cls, height: inches(card.height), weight: `${card.weight} lb`, home_town: card.home_town,
    previous_school: card.origin_name ?? card.juco_school ?? "", agent: card.agent ?? "none on file",
  };
  return FIELD_ORDER.map(([key, label]) => {
    const sources: FieldSource[] = [];
    for (const r of recs) {
      const v = r.fields[key];
      if (v === undefined || v === null || v === "") continue;
      if ((key === "previous_school" || key === "class") && r.feed === "hs") continue;
      const shown = key === "height" ? inches(Number(v)) : key === "weight" ? `${v} lb` : String(v);
      sources.push({ feed: FEED_NAME[r.feed] ?? r.feed, day: r.day, value: shown });
    }
    if (key === "agent") {
      for (const e of evs) if (e.type === "agent_change") sources.push({ feed: "Portal feed", day: e.day, value: e.agent ?? "no agent" });
    }
    const distinct = new Set(sources.filter((s) => s.feed !== "High school feed").map((s) => s.value.toLowerCase().replace(/[^a-z0-9]/g, "")));
    // Feeds abbreviate school names, so that field shows the full name and spelling differences are not conflicts.
    const school = key === "previous_school";
    return { field: label, platform: (school ? undefined : pickSource(sources)?.value) ?? onFile[key], sources, conflict: !school && distinct.size > 1 };
  });
}

export async function profile(vid: string, day: number, id: string): Promise<Profile | null> {
  const card = await athleteCard(vid, day, id);
  if (!card) return null;
  const c = await sb();
  const [recs, evs, st, note, meta, sch] = await Promise.all([
    rpcRows<SourceRecord>("tpi_profile_recs", { p_day: day, p_id: id }),
    c.from("events").select("day, type, agent, detail").eq("athlete_id", id).lte("day", day).order("day").order("id").then(ok<{ day: number; type: string; agent: string | null; detail: string }>),
    c.from("stats").select("season, source, games, stat_label, stat_value").eq("athlete_id", id).order("season", { ascending: false }).then(ok<{ season: number; source: string; games: number; stat_label: string; stat_value: number }>),
    c.from("notes").select("status, note").eq("visitor", vid).eq("athlete_id", id).then(ok<{ status: string | null; note: string | null }>),
    c.from("athletes").select("hs_school, redshirt").eq("id", id).then(ok<{ hs_school: string; redshirt: boolean }>),
    c.from("schools").select("id, name").then(ok<{ id: string; name: string }>),
  ]);
  const fields = fieldRows(card, recs, evs);
  const nm = (sid: string | null | undefined) => sch.find((s) => s.id === sid)?.name ?? "a school";
  const timeline: TimelineItem[] = [];
  for (const e of evs) {
    if (e.type === "entered") timeline.push({ day: e.day, text: `Entered the portal${card.origin_name ? ` from ${card.origin_name}` : card.juco_school ? ` from ${card.juco_school}` : ""}` });
    if (e.type === "withdrew") timeline.push({ day: e.day, text: "Withdrew from the portal" });
    if (e.type === "agent_change") timeline.push({ day: e.day, text: e.agent ? `Signed with ${e.agent}` : "Left agent representation" });
  }
  for (const r of recs) {
    if (r.arrival) timeline.push({ day: r.day, text: `Listed on the ${nm(String(r.fields["school_id"]))} roster (${card.link_method === "rule" ? "matched by rules" : "approved by you"})` });
  }
  timeline.sort((a, b) => a.day - b.day);
  return { card, fields, timeline, stats: st, note: note[0] ?? null, hs_school: meta[0].hs_school, redshirt: meta[0].redshirt };
}
