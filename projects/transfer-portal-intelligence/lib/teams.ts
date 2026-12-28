import { rpc, rows as rpcRows, sb } from "./db";
import { CLASSES, POSITIONS, SCHOOLS, statText, type Sport } from "./domain";
import { ok, type AthleteCard } from "./queries";

export interface TeamRow { id: string; name: string; conf: string; departures: number; arrivals: number; net: number; open_slots: number }

export async function teamIndex(_vid: string, day: number): Promise<TeamRow[]> {
  const [rows, needs, cs] = await Promise.all([
    rpcRows<{ id: string; dep: number; arr: number }>("tpi_team_counts", { p_day: day }),
    rpcRows<{ school: string; sport: string; position: string; n: number }>("tpi_needs", { p_day: day }),
    sb().then((c) => c.from("conferences").select("id, name")).then(ok<{ id: string; name: string }>),
  ]);
  return SCHOOLS.map((s) => {
    const r = rows.find((x) => x.id === s.id)!;
    const open = needOf(needs.filter((x) => x.school === s.id)).reduce((n, x) => n + x.open, 0);
    return { id: s.id, name: s.name, conf: cs.find((c) => c.id === s.conf)!.name, departures: r.dep, arrivals: r.arr, net: r.arr - r.dep, open_slots: open };
  });
}

export interface Need { sport: Sport; position: string; target: number; returning: number; open: number }

function needOf(rows: { sport: string; position: string; n: number }[]): Need[] {
  const out: Need[] = [];
  for (const sport of Object.keys(POSITIONS) as Sport[])
    for (const p of POSITIONS[sport]) {
      const returning = rows.find((r) => r.sport === sport && r.position === p.pos)?.n ?? 0;
      out.push({ sport, position: p.pos, target: p.target, returning, open: Math.max(0, p.target - returning) });
    }
  return out;
}

export async function teamNeeds(_vid: string, day: number, school: string): Promise<Need[]> {
  const rows = await rpcRows<{ school: string; sport: string; position: string; n: number }>("tpi_needs", { p_day: day });
  return needOf(rows.filter((r) => r.school === school));
}

export interface Fit { athlete: AthleteCard; reason: string; need: Need }

export async function teamFits(_vid: string, day: number, school: string, sport: Sport, needs: Need[]): Promise<Fit[]> {
  const open = needs.filter((n) => n.sport === sport && n.open > 0);
  if (!open.length) return [];
  const pool = await rpcRows<AthleteCard>("tpi_fit_pool", { p_day: day, p_sport: sport, p_positions: open.map((n) => n.position), p_school: school });
  const fits: Fit[] = [];
  for (const n of open) {
    for (const a of pool.filter((x) => x.position === n.position).slice(0, Math.min(3, Math.max(1, n.open)))) {
      fits.push({ athlete: a, need: n, reason: `${n.position}: ${n.returning} of ${n.target} returning, ${n.open} open. ${a.cls}, ${a.elig_left} year${a.elig_left === 1 ? "" : "s"} of eligibility left, ${a.prod} production (${statText(a.stat_value, a.stat_label)}).` });
    }
  }
  return fits;
}

export interface MatrixRow { position: string; counts: Record<string, number>; total: number; target: number }

export async function rosterMatrix(_vid: string, day: number, school: string, sport: Sport): Promise<MatrixRow[]> {
  const rows = await rpcRows<{ position: string; cls: string; n: number }>("tpi_roster", { p_day: day, p_school: school, p_sport: sport });
  return POSITIONS[sport].map((p) => {
    const counts: Record<string, number> = {};
    for (const c of CLASSES) counts[c] = rows.find((r) => r.position === p.pos && r.cls === c)?.n ?? 0;
    return { position: p.pos, counts, total: Object.values(counts).reduce((a, b) => a + b, 0), target: p.target };
  });
}

export async function teamMoves(_vid: string, day: number, school: string): Promise<{ departures: AthleteCard[]; arrivals: AthleteCard[] }> {
  return rpc<{ departures: AthleteCard[]; arrivals: AthleteCard[] }>("tpi_moves", { p_day: day, p_school: school });
}

/** Open spots per school in one sport of the invented season. */
export async function openSpots(day: number, sport: Sport): Promise<Map<string, Need[]>> {
  const rows = await rpcRows<{ school: string; sport: string; position: string; n: number }>("tpi_needs", { p_day: day });
  return new Map(SCHOOLS.map((s) => [s.id, needOf(rows.filter((r) => r.school === s.id)).filter((n) => n.sport === sport && n.open > 0)]));
}
