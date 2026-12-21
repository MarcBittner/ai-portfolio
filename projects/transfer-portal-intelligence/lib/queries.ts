import { q } from "./db";
import { buildWhere, validateFilters, type Filters } from "./filters";

export const CUR = `
links_eff AS (
  SELECT record_id, athlete_id, 'rule'::text AS method FROM links
  UNION ALL
  SELECT record_id, athlete_id, 'approved'::text FROM decisions WHERE visitor = $1 AND verdict = 'merge' AND athlete_id IS NOT NULL
),
commits AS (
  SELECT DISTINCT ON (l.athlete_id) l.athlete_id, l.method, r.id AS record_id, r.day AS commit_day, r.fields->>'school_id' AS dest
  FROM links_eff l JOIN source_records r ON r.id = l.record_id WHERE r.day <= $2 ORDER BY l.athlete_id, r.day
),
lastev AS (
  SELECT DISTINCT ON (athlete_id) athlete_id, type, day AS ev_day FROM events WHERE type IN ('entered','withdrew') AND day <= $2 ORDER BY athlete_id, day DESC, id DESC
),
agents AS (
  SELECT DISTINCT ON (athlete_id) athlete_id, agent FROM events WHERE type = 'agent_change' AND day <= $2 ORDER BY athlete_id, day DESC, id DESC
),
c0 AS (
  SELECT a.*, le.type AS last_type, CASE WHEN le.type = 'entered' THEN le.ev_day END AS entry_day, c.commit_day, c.dest, c.method AS link_method, c.record_id AS commit_record,
    CASE WHEN c.dest IS NOT NULL AND le.type = 'entered' THEN 'committed' WHEN le.type = 'entered' THEN 'portal' ELSE 'rostered' END AS status,
    CASE WHEN c.dest IS NOT NULL AND le.type = 'entered' THEN c.dest WHEN le.type = 'entered' THEN NULL ELSE a.school_id END AS cur_school_id,
    CASE WHEN ag.athlete_id IS NOT NULL THEN ag.agent ELSE a.agent_base END AS agent
  FROM athletes a
  LEFT JOIN lastev le ON le.athlete_id = a.id
  LEFT JOIN commits c ON c.athlete_id = a.id AND le.type = 'entered'
  LEFT JOIN agents ag ON ag.athlete_id = a.id
  WHERE a.school_id IS NOT NULL OR le.type IS NOT NULL
),
p AS (
  SELECT c0.*, s.conf_id, s.name AS cur_name, os.name AS origin_name, os.conf_id AS origin_conf
  FROM c0 LEFT JOIN schools s ON s.id = c0.cur_school_id LEFT JOIN schools os ON os.id = c0.school_id
)`;
export const WITH_CUR = `WITH ${CUR}`;

export interface AthleteCard {
  id: string; first: string; last: string; sport: string; position: string; cls: string; elig_left: number; height: number; weight: number;
  home_town: string; home_state: string; status: string; cur_name: string | null; origin_name: string | null; juco_school: string | null;
  agent: string | null; stat_label: string; stat_value: number; prod: string; entry_day: number | null; commit_day: number | null; conf_id: string | null;
  link_method: string | null; total?: number;
}

export const PAGE = 25;

export async function searchAthletes(vid: string, day: number, f: Filters, page = 1): Promise<{ rows: AthleteCard[]; total: number }> {
  const w = buildWhere(f, 3);
  const off = Math.max(0, (page - 1) * PAGE);
  const rows = await q<AthleteCard>(
    `${WITH_CUR} SELECT p.*, count(*) OVER ()::int AS total FROM p WHERE ${w.sql}
     ORDER BY (p.status = 'portal') DESC, p.entry_day DESC NULLS LAST, p.stat_value DESC, p.id LIMIT ${PAGE} OFFSET ${off}`,
    [vid, day, ...w.params],
  );
  if (!rows.length && off > 0) return { rows: [], total: (await countAthletes(vid, day, f)) };
  return { rows, total: rows[0]?.total ?? 0 };
}

export async function countAthletes(vid: string, day: number, f: Filters): Promise<number> {
  const w = buildWhere(f, 3);
  return (await q<{ n: number }>(`${WITH_CUR} SELECT count(*)::int AS n FROM p WHERE ${w.sql}`, [vid, day, ...w.params]))[0].n;
}

export async function memberIds(vid: string, day: number, f: Filters): Promise<string[]> {
  const w = buildWhere(f, 3);
  return (await q<{ id: string }>(`${WITH_CUR} SELECT p.id FROM p WHERE ${w.sql} ORDER BY p.id`, [vid, day, ...w.params])).map((x) => x.id);
}

export async function athleteCard(vid: string, day: number, id: string): Promise<AthleteCard | null> {
  return (await q<AthleteCard>(`${WITH_CUR} SELECT p.* FROM p WHERE p.id = $3`, [vid, day, id]))[0] ?? null;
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

export async function feedEvents(vid: string, day: number, all: boolean, teams: string[], athleteIds: string[], limit = 60): Promise<FeedEvent[]> {
  const rows = await q<FeedEvent>(
    `WITH links_eff AS (
       SELECT record_id, athlete_id, 'rule'::text AS method FROM links
       UNION ALL SELECT record_id, athlete_id, 'approved' FROM decisions WHERE visitor = $1 AND verdict = 'merge' AND athlete_id IS NOT NULL
     ), ev AS (
       SELECT CASE e.type WHEN 'agent_change' THEN (CASE WHEN e.agent IS NULL THEN 'agent_left' ELSE 'agent_signed' END) ELSE e.type END AS kind,
         e.day, e.athlete_id, e.agent, NULL::text AS method, a.school_id AS from_id, NULL::text AS to_id
       FROM events e JOIN athletes a ON a.id = e.athlete_id WHERE e.day <= $2
       UNION ALL
       SELECT 'committed', r.day, l.athlete_id, NULL, l.method, a.school_id, r.fields->>'school_id'
       FROM links_eff l JOIN source_records r ON r.id = l.record_id JOIN athletes a ON a.id = l.athlete_id WHERE r.day <= $2
     )
     SELECT ev.kind, ev.day, ev.athlete_id, a.first, a.last, a.sport, a.position, a.cls, COALESCE(fs.name, a.juco_school) AS from_name, ts.name AS to_name,
       ev.agent, ev.method, ev.from_id, ev.to_id
     FROM ev JOIN athletes a ON a.id = ev.athlete_id LEFT JOIN schools fs ON fs.id = ev.from_id LEFT JOIN schools ts ON ts.id = ev.to_id
     WHERE ($5::boolean OR ev.from_id = ANY($3::text[]) OR ev.to_id = ANY($3::text[]) OR ev.athlete_id = ANY($4::text[]))
     ORDER BY ev.day DESC, ev.athlete_id LIMIT ${limit}`,
    [vid, day, teams.length ? teams : null, athleteIds && athleteIds.length ? athleteIds : null, all],
  );
  return rows;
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
export const inches = (n: number) => `${Math.floor(n / 12)}'${n % 12}"`;

export async function profile(vid: string, day: number, id: string): Promise<Profile | null> {
  const card = await athleteCard(vid, day, id);
  if (!card) return null;
  const [recs, evs, st, note, meta] = await Promise.all([
    q<{ feed: string; day: number; fields: Record<string, unknown>; record_id: string; arrival: boolean }>(
      `WITH links_eff AS (
         SELECT record_id, athlete_id FROM links
         UNION ALL SELECT record_id, athlete_id FROM decisions WHERE visitor = $1 AND verdict = 'merge' AND athlete_id IS NOT NULL
       )
       SELECT r.feed, r.day, r.fields, r.id AS record_id, (r.athlete_id IS NULL) AS arrival FROM source_records r WHERE r.accepted AND r.day <= $2 AND (r.athlete_id = $3 OR r.id IN (SELECT record_id FROM links_eff WHERE athlete_id = $3))
       ORDER BY r.day`,
      [vid, day, id],
    ),
    q<{ day: number; type: string; agent: string | null; detail: string }>("SELECT day, type, agent, detail FROM events WHERE athlete_id = $1 AND day <= $2 ORDER BY day, id", [id, day]),
    q<{ season: number; source: string; games: number; stat_label: string; stat_value: number }>("SELECT season, source, games, stat_label, stat_value FROM stats WHERE athlete_id = $1 ORDER BY season DESC", [id]),
    q<{ status: string | null; note: string | null }>("SELECT status, note FROM notes WHERE visitor = $1 AND athlete_id = $2", [vid, id]),
    q<{ hs_school: string; redshirt: boolean }>("SELECT hs_school, redshirt FROM athletes WHERE id = $1", [id]),
  ]);
  const platform: Record<string, string> = {
    position: card.position, class: card.cls, height: inches(card.height), weight: `${card.weight} lb`, home_town: card.home_town,
    previous_school: card.origin_name ?? card.juco_school ?? "", agent: card.agent ?? "none on file",
  };
  const feedName: Record<string, string> = { portal: "Portal feed", juco: "JUCO feed", hs: "High school feed", roster: "Roster feed" };
  const fields: ProfileField[] = FIELD_ORDER.map(([key, label]) => {
    const sources: FieldSource[] = [];
    for (const r of recs) {
      const v = r.fields[key];
      if (v === undefined || v === null || v === "") continue;
      if ((key === "previous_school" || key === "class") && r.feed === "hs") continue;
      const shown = key === "height" ? inches(Number(v)) : key === "weight" ? `${v} lb` : String(v);
      sources.push({ feed: feedName[r.feed] ?? r.feed, day: r.day, value: shown });
    }
    if (key === "agent") {
      for (const e of evs) if (e.type === "agent_change") sources.push({ feed: "Portal feed", day: e.day, value: e.agent ?? "no agent" });
    }
    const distinct = new Set(sources.filter((s) => s.feed !== "High school feed").map((s) => s.value.toLowerCase().replace(/[^a-z0-9]/g, "")));
    const prevAliasOnly = key === "previous_school";
    const conflict = prevAliasOnly ? false : distinct.size > 1;
    return { field: label, platform: platform[key], sources, conflict };
  });
  const sch = await q<{ id: string; name: string }>("SELECT id, name FROM schools");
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
