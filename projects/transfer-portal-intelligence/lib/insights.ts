import { q } from "./db";
import { DAYS } from "./domain";
import { WITH_CUR } from "./queries";
import { teamIndex, type TeamRow } from "./teams";

export interface Insights {
  totals: { entered: number; committed: number; in_portal: number; withdrawn: number; with_agent: number };
  byDay: { day: number; n: number }[];
  before: number;
  conf: { id: string; name: string; left: number; arrived: number; net: number }[];
  flow: { from_name: string; to_name: string; n: number }[];
  pos: { sport: string; position: string; entered: number; committed: number; in_portal: number }[];
  ttc: { n: number; avg: number | null; median: number | null; b1: number; b2: number; b3: number; b4: number };
  teams: TeamRow[];
}

export async function insights(vid: string, day: number): Promise<Insights> {
  const [tot, byDay, conf, flow, pos, ttc, teams] = await Promise.all([
    q<Insights["totals"] & { n: number }>(
      `${WITH_CUR} SELECT count(*) FILTER (WHERE status IN ('portal','committed'))::int AS entered, count(*) FILTER (WHERE status = 'committed')::int AS committed,
         count(*) FILTER (WHERE status = 'portal')::int AS in_portal,
         (SELECT count(*)::int FROM events WHERE type = 'withdrew' AND day <= $2) AS withdrawn,
         count(*) FILTER (WHERE status IN ('portal','committed') AND agent IS NOT NULL)::int AS with_agent FROM p`,
      [vid, day],
    ),
    q<{ day: number; n: number }>("SELECT day, count(*)::int AS n FROM events WHERE type = 'entered' AND day BETWEEN 1 AND $1 GROUP BY day ORDER BY day", [day]),
    q<{ id: string; name: string; left: number; arrived: number }>(
      `${WITH_CUR} SELECT c.id, c.name,
         (SELECT count(*)::int FROM p JOIN schools s ON s.id = p.school_id WHERE s.conf_id = c.id AND p.status IN ('portal','committed')) AS left,
         (SELECT count(*)::int FROM p JOIN schools s ON s.id = p.cur_school_id WHERE s.conf_id = c.id AND p.status = 'committed') AS arrived
       FROM conferences c ORDER BY c.id`,
      [vid, day],
    ),
    q<{ from_name: string; to_name: string; n: number }>(
      `${WITH_CUR} SELECT fc.name AS from_name, tc.name AS to_name, count(*)::int AS n FROM p
       JOIN schools fs ON fs.id = p.school_id JOIN schools ts ON ts.id = p.cur_school_id
       JOIN conferences fc ON fc.id = fs.conf_id JOIN conferences tc ON tc.id = ts.conf_id
       WHERE p.status = 'committed' GROUP BY 1, 2 ORDER BY n DESC`,
      [vid, day],
    ),
    q<Insights["pos"][number]>(
      `${WITH_CUR} SELECT sport, position, count(*) FILTER (WHERE status IN ('portal','committed'))::int AS entered,
         count(*) FILTER (WHERE status = 'committed')::int AS committed, count(*) FILTER (WHERE status = 'portal')::int AS in_portal
       FROM p GROUP BY 1, 2 HAVING count(*) FILTER (WHERE status IN ('portal','committed')) > 0 ORDER BY entered DESC, sport, position`,
      [vid, day],
    ),
    q<Insights["ttc"]>(
      `${WITH_CUR}, d AS (SELECT commit_day - entry_day AS d FROM p WHERE status = 'committed' AND entry_day IS NOT NULL)
       SELECT count(*)::int AS n, avg(d)::float8 AS avg, percentile_cont(0.5) WITHIN GROUP (ORDER BY d)::float8 AS median,
         count(*) FILTER (WHERE d <= 3)::int AS b1, count(*) FILTER (WHERE d BETWEEN 4 AND 7)::int AS b2, count(*) FILTER (WHERE d BETWEEN 8 AND 14)::int AS b3, count(*) FILTER (WHERE d > 14)::int AS b4 FROM d`,
      [vid, day],
    ),
    teamIndex(vid, day),
  ]);
  const before = (await q<{ n: number }>("SELECT count(*)::int AS n FROM events WHERE type = 'entered' AND day < 1"))[0].n;
  void DAYS;
  return {
    totals: tot[0], byDay, before,
    conf: conf.map((c) => ({ ...c, net: c.arrived - c.left })),
    flow, pos, ttc: ttc[0], teams,
  };
}
