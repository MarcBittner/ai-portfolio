import { cache } from "react";
import { rows, sb } from "./db";
import type { SportKey } from "./ui";

export interface FactSrc { src: string; as_of: string; also?: { src: string; v: string | number } }
export interface RCard {
  id: string; sport: SportKey; name: string; team_id: string; team_name: string; team_color: string | null; conference: string | null; level: string | null; pos: string | null; pos_raw: string | null; cls: string | null;
  height: number | null; weight: number | null; home_city: string | null; home_state: string | null; moves: number | null; clock_left: number | null; status: "rostered" | "portal" | "moved"; status_date: string | null; status_src: string | null;
  dest_team_id: string | null; dest_name: string | null; gp: number | null; gs: number | null; stat_label: string | null; stat_value: number | null; stat_rank: number | null; stat_of: string | null; facts: Record<string, FactSrc>; total?: number;
}
export interface RPlayer extends Omit<RCard, "team_name" | "team_color" | "conference" | "level" | "total"> { first: string; last: string; high_school: string | null; jersey: string | null; seasons: number | null; clock_note: string | null; stat_key: string | null }
export interface RSeason { player_id: string; season: number; label: string; team_id: string | null; team_name: string | null; level: string | null; cls: string | null; gp: number | null; gs: number | null; stats: { k: string; label: string; v: number | string }[] | null; src: string; as_of: string }
export interface RTeam { id: string; sport: SportKey; name: string; nickname: string | null; abbr: string | null; conference: string | null; level: string | null; city: string | null; state: string | null; color: string | null; coach: string | null; coach_since: number | null; coach_changed: boolean | null; coach_note: string | null; coach_src: string | null; coach_as_of: string | null; src: string; as_of: string }
export interface RPortal { id: string; sport: SportKey; cycle: number; player_id: string | null; name: string; pos: string | null; origin_team_id: string | null; origin_name: string | null; dest_team_id: string | null; dest_name: string | null; entered: string | null; src: string; as_of: string }
export interface RNeed { team_id: string; sport: SportKey; pos: string; rank: number; band: "likely" | "possible"; reasons: string[]; facts: Record<string, unknown>; next_window: string }
export interface RBacktest { sport: SportKey; pos: string; tested_on: string; trained_on: string; teams_named: number; hits: number; rule_named: number; rule_hits: number; base_rate: number; note: string; misses: { team: string; why: string }[] }
export interface RMoveup { sport: SportKey; pos: string; from_level: string; to_level: string; n: number; outcomes: Record<string, unknown>; plain: string; years: string }

/** Search over real players. Keys: see r_search in supabase/migrations/0010_real.sql. */
export type RFilters = Partial<{
  sport: SportKey; pos: string[]; cls: string[]; status: string[]; level: string[]; conference: string; team: string; state: string[]; height_min: number; height_max: number; weight_min: number; weight_max: number;
  clock_min: number; moves_min: number; moves_max: number; starts_min: number; days: number; q: string; sort: "newest" | "heaviest" | "tallest" | "stat" | "name";
}>;
export const CYCLE: Record<SportKey, number> = { football: 2027, basketball: 2026 };
export const POSITIONS_REAL: Record<SportKey, string[]> = { football: ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "CB", "S", "K", "P", "LS"], basketball: ["G", "F", "C"] };
export const LEVELS: Record<SportKey, string[]> = { football: ["Power Four", "Group of Six", "FCS"], basketball: ["High major", "Mid major", "Low major"] };

function list<T>(r: { data: unknown; error: { message: string } | null }): T[] {
  if (r.error) throw new Error(r.error.message);
  return (r.data ?? []) as T[];
}
/** Without the NCAA's own count, a football "game" is a box score with a statistic of his in it. A lineman has almost none, so no number of games is given. */
export const sure = <T extends { gp: number | null; gs: number | null }>(r: T, football: boolean): T => (football && r.gs == null ? { ...r, gp: null } : r);
export async function searchReal(f: RFilters, limit = 25, offset = 0): Promise<{ rows: RCard[]; total: number }> {
  const r = (await rows<RCard>("r_search", { f, p_limit: limit, p_offset: offset })).map((x) => sure(x, x.sport === "football"));
  return { rows: r, total: Number(r[0]?.total ?? 0) };
}
export const realCards = async (ids: string[]): Promise<RCard[]> => (ids.length ? (await rows<RCard>("r_cards", { p_ids: ids })).map((x) => sure(x, x.sport === "football")) : []);
export const realTeams = cache(async (sport: SportKey): Promise<RTeam[]> => list(await (await sb()).from("r_teams").select("*").eq("sport", sport).order("name").limit(700)));
export async function realTeam(id: string): Promise<RTeam | null> {
  return list<RTeam>(await (await sb()).from("r_teams").select("*").eq("id", id).limit(1))[0] ?? null;
}
export async function realPlayer(id: string): Promise<{ p: RPlayer; team: RTeam | null; seasons: RSeason[]; portal: RPortal[] } | null> {
  const c = await sb();
  const [p, seasons, portal] = await Promise.all([
    c.from("r_players").select("*").eq("id", id).limit(1).then(list<RPlayer>),
    c.from("r_seasons").select("*").eq("player_id", id).order("season", { ascending: false }).then(list<RSeason>),
    c.from("r_portal").select("*").eq("player_id", id).order("entered", { ascending: false }).then(list<RPortal>),
  ]);
  if (!p[0]) return null;
  const football = p[0].sport === "football";
  return { p: sure(p[0], football), team: await realTeam(p[0].team_id), seasons: seasons.map((x) => sure(x, football)), portal };
}
export const portalRows = async (sport: SportKey, cycle: number, o: { team?: string; limit?: number; offset?: number; pos?: string[] } = {}): Promise<RPortal[]> => {
  let q = (await sb()).from("r_portal").select("*").eq("sport", sport).eq("cycle", cycle).order("entered", { ascending: false, nullsFirst: false }).order("id");
  if (o.team) q = q.or(`origin_team_id.eq.${o.team},dest_team_id.eq.${o.team}`);
  if (o.pos?.length) q = q.in("pos", o.pos);
  return list(await q.range(o.offset ?? 0, (o.offset ?? 0) + (o.limit ?? 50) - 1));
};
/** When the present head coach came, from the source's hire date. Before August 2026 he was there for the whole season. */
export function coachCame(t: Pick<RTeam, "coach" | "coach_note"> | null | undefined): { month: string; recent: boolean } | null {
  const m = /hired (\w+) \d{1,2}, (\d{4})/.exec(t?.coach_note ?? "");
  if (!m) return null;
  return { month: `${m[1]} ${m[2]}`, recent: Date.parse(`${m[1]} 1, ${m[2]}`) >= Date.parse("August 1, 2026") };
}
export const coachReason = (t: Parameters<typeof coachCame>[0]) => { const c = coachCame(t); return !c ? null : c.recent ? `The head coach changed in ${c.month}.` : `New head coach since ${c.month}.`; };
export const needs = async (sport: SportKey, o: { pos?: string; team?: string; limit?: number } = {}): Promise<RNeed[]> => {
  let q = (await sb()).from("r_needs").select("*").eq("sport", sport).order("rank").limit(o.limit ?? 25);
  if (o.pos) q = q.eq("pos", o.pos);
  if (o.team) q = q.eq("team_id", o.team);
  const rows = list<RNeed>(await q);
  const team = new Map((await realTeams(sport)).map((t) => [t.id, t]));
  // The stored reason says "this season"; the page gives the month instead, and leaves the reason out when it is not known.
  return rows.map((n) => ({ ...n, reasons: n.reasons.flatMap((r) => { const said = /^The head coach changed this season\.$/.test(r) ? coachReason(team.get(n.team_id)) : r.replace(/^Seniors in this group made (\d+) of its (\d+) starts in (\d{4})\.$/, "This year's seniors made $1 of the $2 starts these players had in $3."); return said ? [said] : []; }) }));
};
export const backtest = async (sport: SportKey): Promise<RBacktest[]> => list(await (await sb()).from("r_backtest").select("*").eq("sport", sport));
export const moveups = async (sport: SportKey): Promise<RMoveup[]> => list(await (await sb()).from("r_moveup").select("*").eq("sport", sport).order("n", { ascending: false }));
export const insights = async (sport: SportKey): Promise<Record<string, { title: string; data: unknown; src: string; as_of: string }>> =>
  Object.fromEntries(list<{ key: string; title: string; data: unknown; src: string; as_of: string }>(await (await sb()).from("r_insights").select("*").eq("sport", sport)).map((r) => [r.key, r]));
export const feet = (n: number | null | undefined) => (n ? `${Math.floor(n / 12)}'${n % 12}"` : null);
export const stat = (c: Pick<RCard, "stat_label" | "stat_value">) => (c.stat_value == null || !c.stat_label ? null : `${Number(c.stat_value).toLocaleString("en-US", { maximumFractionDigits: 1 })} ${c.stat_label}`);
