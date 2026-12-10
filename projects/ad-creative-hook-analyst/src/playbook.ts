import type { HookStat } from "./stats.ts";

export interface Play {
  id: string;
  rule: string;
  why: string;
  status: "proposed" | "approved" | "rejected";
}

export function proposePlays(stats: HookStat[]): Play[] {
  const plays: Omit<Play, "status">[] = [];
  for (const s of stats) {
    if (s.verdict === "winning")
      plays.push({ id: `scale-${s.hook}`, rule: `Brief 3 new "${s.label}" ads for next week.`, why: `ROAS ${s.roas}; the 90% interval of the lift is ${s.low} to ${s.high}.` });
    if (s.verdict === "losing")
      plays.push({ id: `cut-${s.hook}`, rule: `Move budget away from "${s.label}" openings.`, why: `ROAS ${s.roas}; the 90% interval of the lift is ${s.low} to ${s.high}.` });
    if (s.verdict === "not enough data" && s.hook !== "unclear")
      plays.push({ id: `test-${s.hook}`, rule: `Run a small test of "${s.label}" ads before judging it.`, why: `Only ${s.ads} ads and $${s.spend} spend.` });
  }
  return plays.map((p) => ({ ...p, status: "proposed" }));
}

// Decisions are kept per browser session so one visitor cannot rewrite another's playbook.
const MAX_SESSIONS = 500;
const sessions = new Map<string, Map<string, "approved" | "rejected">>();

export function playbookFor(session: string, stats: HookStat[]): Play[] {
  const decided = sessions.get(session);
  return proposePlays(stats).map((p) => ({ ...p, status: decided?.get(p.id) ?? "proposed" }));
}

export function decide(session: string, id: string, approve: boolean, stats: HookStat[]): Play[] {
  if (!proposePlays(stats).some((p) => p.id === id)) throw new Error("unknown play");
  if (!sessions.has(session) && sessions.size >= MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
  const decided = sessions.get(session) ?? new Map();
  decided.set(id, approve ? "approved" : "rejected");
  sessions.set(session, decided);
  return playbookFor(session, stats);
}
