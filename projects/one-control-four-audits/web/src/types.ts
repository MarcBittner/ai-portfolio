export type RegimeId = "soc2" | "iso" | "fedramp" | "cmmc";
export type State = "na" | "ok" | "collect" | "unknown" | "fix" | "missed" | "open";
export type Go = "yes" | "fix" | "plan" | "unseen" | "no";
export interface Regime { id: RegimeId; name: string; date: string; start: string | null }
export interface System { id: string; name: string; owner: string; scope: RegimeId[]; core: RegimeId[] }
export interface Test { ref: string; limit: number; window: number }
export interface Control {
  id: string; name: string; measure: string; unit: string; more_is_better: boolean; systems: string[]; tests: Partial<Record<RegimeId, Test>>;
  fix_days: number; grows_daily: boolean; hours: number; risk: "high" | "moderate" | "low"; points: number; plan_exempt: boolean;
}
export interface Evidence { control: string; system: string; date: string; value: number }
export interface Book { as_of: string; regimes: Regime[]; systems: System[]; controls: Control[]; evidence: Evidence[]; points_lost_elsewhere: number }

export interface Span { first: string; last: string; state: State; ready: string | null; reading: [string, number] | null }
export interface Cell { control: string; regime: RegimeId; state: State; consequence?: string | null; systems: { system: string; state: State; windows: Span[] }[] }
export interface Spare { days: number; controls: string[] }
export interface Option { kind: "scope" | "date" | "faster"; system?: string; day?: string; weeks?: number; fixes?: { control: string; days: number; planned: number }[]; go: Go; short: string[]; score: number | null; spare?: Spare | null; pulls: number }
export interface Verdict { regime: RegimeId; short: string[]; fixes: string[]; unseen: string[]; blockers: string[]; go: Go; score?: number; spare?: Spare | null; options: Option[] }
export interface Pull { control: string; system: string; owner: string; from: string; to: string; day: string; serves: RegimeId[]; windows: number; hours: number }
export interface Answer {
  as_of: string; verdicts: Verdict[]; cells: Cell[];
  split: { control: string; system: string; value: number; date: string; passes: RegimeId[]; fails: RegimeId[] }[];
  calendar: { list: Pull[]; shared: number; separate: number; hours: number; separate_hours: number };
}
