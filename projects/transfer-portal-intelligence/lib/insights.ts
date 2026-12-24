import { rpc } from "./db";
import { teamIndex, type TeamRow } from "./teams";

export interface Insights {
  totals: { entered: number; active: number; committed: number; in_portal: number; withdrawn: number; with_agent: number };
  byDay: { day: number; n: number }[];
  before: number;
  conf: { id: string; name: string; left: number; arrived: number; net: number }[];
  flow: { from_name: string; to_name: string; n: number }[];
  pos: { sport: string; position: string; entered: number; committed: number; in_portal: number }[];
  ttc: { n: number; avg: number | null; median: number | null; b1: number; b2: number; b3: number; b4: number };
  teams: TeamRow[];
}

// Everyone who ever entered, withdrawals included, so the tile equals the entries listed by day.
export const enteredTotal = (r: { before: number; byDay: { n: number }[] }) => r.before + r.byDay.reduce((sum, d) => sum + d.n, 0);

export async function insights(vid: string, day: number): Promise<Insights> {
  const [r, teams] = await Promise.all([
    rpc<{ tot: Omit<Insights["totals"], "active">; byDay: Insights["byDay"]; before: number; conf: { id: string; name: string; left: number; arrived: number }[]; flow: Insights["flow"]; pos: Insights["pos"]; ttc: Insights["ttc"] }>("tpi_insights", { p_day: day }),
    teamIndex(vid, day),
  ]);
  return { totals: { ...r.tot, entered: enteredTotal(r), active: r.tot.entered }, byDay: r.byDay, before: r.before, conf: r.conf.map((c) => ({ ...c, net: c.arrived - c.left })), flow: r.flow, pos: r.pos, ttc: r.ttc, teams };
}
