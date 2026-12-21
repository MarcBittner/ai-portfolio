import { q } from "./db";
import { CLASSES, POSITIONS, SCHOOLS, type Sport } from "./domain";
import { WITH_CUR, type AthleteCard } from "./queries";

export interface TeamRow { id: string; name: string; conf: string; departures: number; arrivals: number; net: number; open_slots: number }

export async function teamIndex(vid: string, day: number): Promise<TeamRow[]> {
  const rows = await q<{ id: string; dep: number; arr: number }>(
    `${WITH_CUR}
     SELECT s.id, (SELECT count(*)::int FROM p WHERE p.school_id = s.id AND p.status IN ('portal','committed')) AS dep,
       (SELECT count(*)::int FROM p WHERE p.cur_school_id = s.id AND p.status = 'committed') AS arr
     FROM schools s`,
    [vid, day],
  );
  const cs = await q<{ id: string; name: string }>("SELECT id, name FROM conferences");
  const needs = await Promise.all(SCHOOLS.map((s) => teamNeeds(vid, day, s.id)));
  return SCHOOLS.map((s, i) => {
    const r = rows.find((x) => x.id === s.id)!;
    const open = needs[i].reduce((n, x) => n + x.open, 0);
    return { id: s.id, name: s.name, conf: cs.find((c) => c.id === s.conf)!.name, departures: r.dep, arrivals: r.arr, net: r.arr - r.dep, open_slots: open };
  });
}

export interface Need { sport: Sport; position: string; target: number; returning: number; open: number }

export async function teamNeeds(vid: string, day: number, school: string): Promise<Need[]> {
  const rows = await q<{ sport: string; position: string; n: number }>(
    `${WITH_CUR} SELECT p.sport, p.position, count(*)::int AS n FROM p WHERE p.cur_school_id = $3 AND p.elig_left >= 1 GROUP BY 1, 2`,
    [vid, day, school],
  );
  const out: Need[] = [];
  for (const sport of Object.keys(POSITIONS) as Sport[])
    for (const p of POSITIONS[sport]) {
      const returning = rows.find((r) => r.sport === sport && r.position === p.pos)?.n ?? 0;
      out.push({ sport, position: p.pos, target: p.target, returning, open: Math.max(0, p.target - returning) });
    }
  return out;
}

export interface Fit { athlete: AthleteCard; reason: string; need: Need }

export async function teamFits(vid: string, day: number, school: string, sport: Sport, needs: Need[]): Promise<Fit[]> {
  const open = needs.filter((n) => n.sport === sport && n.open > 0);
  if (!open.length) return [];
  const pool = await q<AthleteCard>(
    `${WITH_CUR} SELECT p.* FROM p WHERE p.status = 'portal' AND p.sport = $3 AND p.position = ANY($4::text[]) AND p.elig_left >= 1 AND COALESCE(p.school_id, '') <> $5
     ORDER BY CASE p.prod WHEN 'Elite' THEN 0 WHEN 'High' THEN 1 WHEN 'Solid' THEN 2 ELSE 3 END, p.elig_left DESC, p.stat_value DESC`,
    [vid, day, sport, open.map((n) => n.position), school],
  );
  const fits: Fit[] = [];
  for (const n of open) {
    for (const a of pool.filter((x) => x.position === n.position).slice(0, Math.min(3, Math.max(1, n.open)))) {
      fits.push({ athlete: a, need: n, reason: `${n.position}: ${n.returning} of ${n.target} returning, ${n.open} open. ${a.cls}, ${a.elig_left} year${a.elig_left === 1 ? "" : "s"} of eligibility left, ${a.prod} production (${a.stat_value} ${a.stat_label}).` });
    }
  }
  return fits;
}

export interface MatrixRow { position: string; counts: Record<string, number>; total: number; target: number }

export async function rosterMatrix(vid: string, day: number, school: string, sport: Sport): Promise<MatrixRow[]> {
  const rows = await q<{ position: string; cls: string; n: number }>(
    `${WITH_CUR} SELECT p.position, p.cls, count(*)::int AS n FROM p WHERE p.cur_school_id = $3 AND p.sport = $4 GROUP BY 1, 2`,
    [vid, day, school, sport],
  );
  return POSITIONS[sport].map((p) => {
    const counts: Record<string, number> = {};
    for (const c of CLASSES) counts[c] = rows.find((r) => r.position === p.pos && r.cls === c)?.n ?? 0;
    return { position: p.pos, counts, total: Object.values(counts).reduce((a, b) => a + b, 0), target: p.target };
  });
}

export async function teamMoves(vid: string, day: number, school: string): Promise<{ departures: AthleteCard[]; arrivals: AthleteCard[] }> {
  const departures = await q<AthleteCard>(`${WITH_CUR} SELECT p.* FROM p WHERE p.school_id = $3 AND p.status IN ('portal','committed') ORDER BY p.entry_day DESC, p.id`, [vid, day, school]);
  const arrivals = await q<AthleteCard>(`${WITH_CUR} SELECT p.* FROM p WHERE p.cur_school_id = $3 AND p.status = 'committed' ORDER BY p.commit_day DESC, p.id`, [vid, day, school]);
  return { departures, arrivals };
}
