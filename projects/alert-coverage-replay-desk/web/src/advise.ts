import { evidence } from "./evidence";
import { DAY, covered, mod, type Desk, type Log, type Severity } from "./model";
import { meets, replay, type Replay } from "./replay";

export type Fix =
  | { kind: "work"; id: string; start: number }
  | { kind: "shift"; id: string; by: number }
  | { kind: "agent"; rule: string }
  | { kind: "hire"; id: string };

export interface Tried { fixes: Fix[]; late: Replay["late"]; missed: number; closed: number; empty: number; cost: number; meets: boolean }
export interface Single extends Omit<Tried, "fixes"> { fix: Fix }
/** `people` is the best plan that hands nothing more to the agent, given when the plan itself does. */
export interface Advice { singles: Single[]; plan: Tried | null; people: Tried | null; tried: number }

export function applyFix(d: Desk, f: Fix): Desk {
  switch (f.kind) {
    case "work": return { ...d, work: d.work.map((w) => (w.id === f.id ? { ...w, start: f.start } : w)) };
    case "shift": return { ...d, shifts: d.shifts.map((s) => (s.id === f.id ? { ...s, start: mod(s.start + f.by, DAY) } : s)) };
    case "agent": return { ...d, agentRules: [...new Set([...d.agentRules, f.rule])] };
    case "hire": return { ...d, shifts: d.shifts.map((s) => (s.id === f.id ? { ...s, weekday: s.weekday + 1 } : s)) };
  }
}

const target = (f: Fix) => (f.kind === "agent" ? "agent " + f.rule : f.kind + " " + f.id);
const weight = (late: Record<Severity, number>) => late.critical * 5 + late.high + (late.medium + late.low) / 20;
// Meeting the targets comes first, then the cost, then how long the queue stands without anybody.
const better = (a: Tried, b: Tried) =>
  Number(b.meets) - Number(a.meets) ||
  (a.meets ? a.cost - b.cost || a.empty - b.empty || a.fixes.length - b.fixes.length : 0) ||
  weight(a.late) - weight(b.late) || a.cost - b.cost || a.fixes.length - b.fixes.length;

/** `seen` is the log that really happened: a made-up busier log must not count as proof for the agent.
 *  Replays the log for each possible change, then for combinations of the ones that helped most. */
export function advise(desk: Desk, log: Log, seen: Log = log): Advice {
  const now = replay(desk, log);
  let tried = 0;
  const attempt = (fixes: Fix[]): Tried | null => {
    const d = fixes.reduce(applyFix, desk);
    if (!d.work.every((w) => covered(d, w))) return null;
    tried++;
    const r = replay(d, log);
    const hires = fixes.reduce((sum, f) => (f.kind === "hire" ? sum + desk.sites.find((s) => s.name === desk.shifts.find((x) => x.id === f.id)!.site)!.hireCost : sum), 0);
    const agent = ((r.closed - now.closed) * desk.agentPrice * 365) / log.days;
    return { fixes, late: r.late, missed: r.missed, closed: r.closed, empty: r.empty, cost: Math.round(hires + agent), meets: meets(r, d) };
  };

  const options: Fix[] = [];
  for (const w of desk.work)
    for (let start = 0; start < DAY; start += 30) if (start !== w.start && covered(desk, { ...w, start })) options.push({ kind: "work", id: w.id, start });
  for (const s of desk.shifts) {
    for (const by of [-60, -30, 30, 60]) options.push({ kind: "shift", id: s.id, by });
    options.push({ kind: "hire", id: s.id });
  }
  for (const e of evidence(seen, desk.missLimit)) if (e.allowed && !desk.agentRules.includes(e.rule)) options.push({ kind: "agent", rule: e.rule });

  const singles = options.flatMap((f) => attempt([f]) ?? []).sort(better);
  const search = (singles: Tried[]): Tried | null => {
    // The two best times for each meeting are enough to combine; the rest are near copies. A shift has only four.
    const times = new Map<string, number>();
    const useful = singles.filter((t) => {
      const k = target(t.fixes[0]);
      times.set(k, (times.get(k) ?? 0) + 1);
      return t.fixes[0].kind !== "work" || times.get(k)! <= 2;
    });
    const extend = (base: Tried[], pairs = false) =>
      base.flatMap((t, i) => useful.slice(pairs ? i + 1 : 0).flatMap((u) => (t.fixes.some((f) => target(f) === target(u.fixes[0])) ? [] : (attempt([...t.fixes, ...u.fixes]) ?? []))));
    const pairs = extend(useful, true);
    const triples = extend(pairs.sort(better).slice(0, 8));
    const best = [...singles, ...pairs, ...triples].sort(better)[0];
    return best && !meets(now, desk) && (best.meets || weight(best.late) < weight(now.late)) ? best : null;
  };
  const plan = search(singles);
  const usesAgent = plan?.fixes.some((f) => f.kind === "agent");
  const seenOne = new Set<string>();
  return {
    tried,
    plan,
    people: usesAgent ? search(singles.filter((t) => t.fixes[0].kind !== "agent")) : null,
    singles: singles.filter((t) => weight(t.late) < weight(now.late) && !seenOne.has(target(t.fixes[0])) && seenOne.add(target(t.fixes[0])))
      .map(({ fixes, ...rest }) => ({ ...rest, fix: fixes[0] })),
  };
}
