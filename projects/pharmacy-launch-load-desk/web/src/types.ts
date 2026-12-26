export type Kind = "launch" | "fix" | "legal";
export interface Step { id: string; name: string; limit: number; share_pct: number }
export interface Team { id: string; name: string; engineers: number; upkeep_pct: number }
export interface Item {
  id: string; name: string; kind: Kind; effort: Record<string, number>; max_people: number; test_weeks: number;
  after?: string[]; due?: string | null; volume?: number; ramp_weeks?: number; margin?: number; delay_cost?: number;
  shares?: Record<string, number>; small_start?: boolean; step?: string | null; gain?: number;
  upkeep_team?: string | null; upkeep_cut?: number; tested_pct?: number | null;
}
export interface Scenario {
  start: string; weekly_volume: number; growth_pct: number; reserve_pct: number; untested_pct: number; late_cost: number;
  steps: Step[]; teams: Team[]; items: Item[];
}
export interface LaunchRow {
  id: string; name: string; volume: number; promised: string | null; live: string | null; live_week: number | null;
  first: string | null; first_week: number | null; weeks_late: number; verdict: string; why: string; state: string;
  small_start: boolean; small_running: boolean; offer_pct: number | null; offer_date: string | null;
}
export interface Lean {
  id: string; name: string; half_pct: number; late: number; net: number; legal_weeks: number;
  moves: { name: string; before: string; after: string }[];
}
export interface View {
  order: string[]; hold: boolean; launches: LaunchRow[]; load: number[][]; need: number[][]; limit: number[][];
  teams: { id: string; name: string; free_per_week: number; asked: number; weeks_of_work: number | null }[];
  work: { id: string; ready: string | null; ready_week: number | null; missed_weeks: number; due: string | null }[];
  late: number; longest_wait_days: number; net: number; margin: number; delay_cost: number; late_cost: number;
  legal_weeks: number; on_time: number; first_over: { week: string; step: string; load: number } | null;
  can_wait: { id: string; name: string; weeks: number }[]; leans_on: Lean[];
}
export interface Result { weeks: string[]; today: View; plan: View; tried?: number }
export interface Note { text: string; source: "model" | "rules"; label: string; reason: string }
