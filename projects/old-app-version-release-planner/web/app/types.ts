export type Kind = "ship" | "keep" | "patch" | "wait" | "drop";
export type Team = "backend" | "mobile" | "web";
export const TEAMS: Team[] = ["backend", "mobile", "web"];

export type Change = {
  id: string; title: string; endpoint: string; before: unknown; after: unknown;
  value_per_week: number; loss_per_user_week: number; loses: string;
  work: Partial<Record<Team, number>>; keep_old: Partial<Record<Team, number>>;
  carry_days: number; patch_days: number; locked: Kind | null; patched_pct: number | null;
};
export type Build = {
  name: string; platform: string; version: string; runtime: string; stuck: number; users: number[];
  reads: Record<string, Record<string, unknown>>;
};
export type Plan = {
  week_of: string; weeks: number; limit_pct: number; patch_reach_pct: number; day_cost: number;
  app_value_per_user_week: number; quit_pct: number; free_days: Partial<Record<Team, number>>;
  builds: Build[]; changes: Change[];
};
export type Way = {
  kind: Kind; label: string; value: number; harm: number; work: number; score: number;
  days: Partial<Record<Team, number>>; until: string | null; feasible: boolean; why_not: string; people_peak: number;
};
export type Option = Way & { verdict: string; chosen: boolean };
export type Decision = Way & {
  id: string; title: string; breaks: string[]; people_now: number; options: Option[]; blocked_by: string; unchecked: string;
  better: string; locked: boolean; against_advice: number; patched_pct: number | null; needs_reach: number | null;
};
export type Cell = { problems: { path: string; why: string }[]; unproven: string[]; already: string[] };
export type Result = {
  score: number; exact: boolean; ideal: number; wall: string | null; decisions: Decision[];
  walls: { version: string; lost: number; lost_pct: number; blocked: number; cost: number; feasible: boolean; score: number | null }[];
  violations: string[]; users_now: number; broken_pct_peak: number; broken_people_peak: number;
  as_asked: { broken_pct_peak: number; broken_people_peak: number };
  days: Record<Team, { used: number; free: number }>;
  more_days: { team: Team; days: number | null; gain: number; moves: { title: string; from: Kind; to: Kind }[] }[];
  builds: { name: string; now: number; stuck: number; patchable: boolean; keep: number; by_week: number[]; cells: Cell[] }[];
  week_dates: string[];
};
export type Answer = { plan: Plan; result: Result };
export type Note = { text: string; source: "model" | "rules"; why: string; refused: string[] };
