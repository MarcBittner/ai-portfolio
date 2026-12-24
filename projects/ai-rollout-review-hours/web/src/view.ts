import type { Action, Decision, Person, Plan, Rules, Team } from "./types";

export const DEFAULT_RULES: Rules = { margin: 5, min_changes: 30, pace: 400, skim_limit: 20, growth: 25 };
export const emptyPlan = (): Plan => ({ files: null, scopes: {}, rules: { ...DEFAULT_RULES }, loans: [], decisions: {} });

const URGENCY: Record<Action, number> = { narrow: 0, hold: 1, widen: 2 };

/** Keyed on the advice without loans, so that rows do not jump while the reader is lending hours. */
export const byUrgency = (teams: Team[]): Team[] =>
  [...teams].sort((a, b) => URGENCY[a.advice_before_loans] - URGENCY[b.advice_before_loans] || a.team.localeCompare(b.team));

export const signed = (n: number | null): string => (n === null ? "–" : `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n).toFixed(1)}`);
export const hours = (n: number): string => `${Number(n.toFixed(1))} h`;

export function scale(teams: Team[], margin: number, width: number): { x: (v: number) => number; reach: number } {
  const ends = teams.flatMap((t) => [t.compare.raw_gap, t.compare.low, t.compare.high]).filter((v): v is number => v !== null);
  const reach = Math.ceil(Math.max(margin, 5, ...ends.map(Math.abs)) / 5) * 5;
  return { reach, x: (v) => ((v + reach) / (2 * reach)) * width };
}

export interface Target { team: string; area: string; short: number }

/** Where a reviewer could lend time: areas they know in other teams, the shortest of hours first. */
export function targetsFor(p: Person | undefined, teams: Team[]): Target[] {
  if (!p) return [];
  return teams
    .filter((t) => t.team !== p.team)
    .flatMap((t) => t.areas.filter((a) => p.areas.includes(a.area))
      .map((a) => ({ team: t.team, area: a.area, short: Math.max(a.short, a.short_after_widening) })))
    .sort((a, b) => b.short - a.short);
}

export const movedByLoans = (teams: Team[]): Team[] => teams.filter((t) => t.advice !== t.advice_before_loans);

export const actionFor = (t: Team, d: Decision | undefined): Action => (d?.action && t.options[d.action] ? d.action : t.advice);

/** Changing a team's present use can rule out a call made earlier. Only calls that still stand go to the server. */
export const decisionsToSend = (teams: Team[], decisions: Record<string, Decision>): Record<string, Decision> =>
  Object.fromEntries(teams.filter((t) => actionFor(t, decisions[t.team]) !== t.advice).map((t) => [t.team, decisions[t.team]]));

export const missingReason = (t: Team, d: Decision | undefined): boolean =>
  actionFor(t, d) !== t.advice && (d?.reason.trim().replace(/\s+/g, " ").length ?? 0) < 10;

export function failuresText(n: number | null): string {
  if (n === null) return "cannot be judged";
  if (Math.abs(n) < 0.05) return "about the same";
  return `${Math.abs(n)} ${n > 0 ? "more" : "fewer"}`;
}
