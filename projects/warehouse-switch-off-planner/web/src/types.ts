export type Answer = "keep" | "agreed";
export type Files = { tables: string; jobs: string; log: string };
export type Terms = {
  start: string; renewal: string; engineers: number; day_rate: number; license: number; new_monthly: number;
  compare_weeks: number; testing: number; months: number; stopped: string[]; owners: Record<string, Answer>;
};
export type Desk = { files: Files; terms: Terms };
export type Total = {
  tables: number; size_gb: number; jobs: number; readers: number; days: number; built: string; off: string;
  in_time: boolean; work_cost: number; new_cost: number; cost: number;
};
export type Fate = {
  move: boolean; readers: string[]; path: string[]; ask: string[]; state: "moves" | "agreed" | "waiting" | "follows"; follows: string[]; stopped: string[];
};
export type LogLine = { who: string; kind: "reader" | "system"; runs: number; months: string[] };
export type Table = {
  name: string; size_gb: number; area: string; days: number; fate: Fate; makers: string[]; feeds: string[]; log: LogLine[];
};
export type Job = { name: string; schedule: string; view: boolean; text: string; moving: boolean; days: number; constructs: string[] };
export type Wave = { reader: string; start: number; days: number; first: string; last: string; tables: string[]; jobs: string[]; both: number };
export type Reader = { who: string; runs: number; last: string; stopped: boolean; in_window: boolean; tables: number };
export type Plan = {
  total: Total; everything: Total; engineers_needed: number | null; both_sides: number; exact: boolean; waiting: string[];
  lost: Record<string, string[]>; log_short: boolean; window: string[]; log_months: string[]; empty_months: string[];
  blind: Record<string, number>; blind_jobs: string[]; unlisted: string[]; kept_name: string; readers: Reader[]; tables: Table[];
  jobs: Job[]; waves: Wave[]; rates: Record<string, number>; constructs: Record<string, number>; model: boolean;
};
export type Question = { text: string; holds: string; source: "model" | "rejected" | "rule"; wrong: string[]; asked: boolean };
