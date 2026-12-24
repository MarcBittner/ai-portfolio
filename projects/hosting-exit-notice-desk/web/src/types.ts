export type Skill = "devops" | "cloud" | "systems";
export type Site = "us" | "india";
export type Choice = "notice" | "extend" | "renew";
export type People = Record<Skill, number>;

export interface Environment {
  name: string; weeks: number; started: boolean; devops: number; cloud: number; systems: number; us_only: boolean;
  after: string; bake_weeks: number; aws_monthly: number; freezes: { start: string; end: string }[];
  freeze_lifted: boolean; freeze_credit: number;
}
export interface Work {
  name: string; end: string; us: People; india: People; cost_per_week: number; can_pause: boolean; paused: boolean; why: string;
}
export interface Plan {
  as_of: string;
  hosting: {
    notice_due: string; term_end: string; monthly_fee: number; renewal_months: number; renewal_uplift_pct: number;
    extension_months: number; extension_premium_pct: number; holdover_pct: number; holdover_max_months: number;
  };
  aws: { baseline_monthly: number; spent_to_date: number; build_share_pct: number; years: { end: string; commitment: number }[] };
  team: Record<Skill, { us: number; india: number; run_us: number; run_india: number }>;
  contractors: { lead_weeks: number; us_weekly: number; india_weekly: number };
  work: Work[];
  environments: Environment[];
  finished: { name: string; planned: number; actual: number }[];
  extra: { skill: Skill; site: Site }[];
  dark_tolerance_pct: number;
  cutovers_per_weekend: number;
}
export interface Option {
  key: Choice; label: string; paid_to: string; goes_dark: string; fixed: number; holdover: number; expected: number;
  bad_case: number; in_time: number; dark: number; allowed: boolean; why: string;
}
export interface Move {
  kind: "pause" | "lift" | "hire"; target: string; label: string; saves: number | null; in_time_after: number;
  choice_after: Choice | null; changes_answer: boolean; price: number;
}
export interface Client {
  name: string; start: string | null; cut_p50: string | null; cut_p90: string | null; off_p50: string | null;
  off_p90: string | null; in_time: number; last_out: number; frozen: number;
}
export interface Result {
  choice: Choice | null; cost: number | null; in_time: number; options: Option[]; runs: number; days_left: number;
  finish: { p50: string | null; p90: string | null }; paper: { choice: Choice | null; finish: string | null };
  aws: { end: string; commitment: number; usage: number; shortfall: number }[]; aws_bill: number; move_costs: number;
  clients: Client[]; capacity: { skill: string; site: string; people: number; run: number; work: number; free: number }[];
  blocked: string[]; warnings: string[]; reasons: string[]; moves: Move[]; note: string;
}
interface Outcome { cost: number | null; choice: Choice | null; in_time: number }
export interface Improved { plan: Plan; steps: string[]; tried: number; before: Outcome; after: Outcome }
