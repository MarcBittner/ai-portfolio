export type Verdict = "go" | "fix" | "test" | "redo" | "stop";
export type Pilot = { name: string; owner: string; annual_cases: number; hourly_rate: number; yearly_cost: number; left_out: string[] };
export type Settings = { limit_points: number; reads_per_week: number };
export type Book = { log: string | null; pilots: Pilot[]; settings: Settings };
export type Sample = { pilots: Omit<Pilot, "left_out">[]; settings: Settings; claims: Record<string, string>; about: Record<string, string> };
export type Quality = {
  ai_reads: number; usual_reads: number; ai_wrong: number; usual_wrong: number;
  diff: number | null; lo: number | null; hi: number | null; status: "within" | "worse" | "unsure"; more_reads: number;
};
export type Time = {
  reported: number | null; with_rework: number | null; same_kind: number | null; fair: number | null;
  lo: number | null; hi: number | null; reviewers: number; by_reviewer: { reviewer: string; saving: number }[];
};
export type Result = {
  name: string; owner: string; verdict: Verdict; label: string; why: string[]; action: string; time: Time; break_even: number;
  overall: Quality; groups: (Quality & { group: string })[]; left_out: string[]; left_out_cases: number; cases: number;
  reported_hours: number | null; hours_year: number | null; net_year: number | null; pays_below_cost: number | null; warnings: string[];
};
export type Read = { pilot: string; reads: number; net_year: number; per_read: number; done_week: number; groups: { group: string; reads: number }[] };
export type Decision = {
  pilots: Result[]; notices: string[]; reads: Read[]; note: string;
  head: { reported_hours: number; backed_hours: number; counts: Record<Verdict, number> };
};
export type Claim = { quote: string; verdict: string; log_says: string; found_by: "model" | "rules" };
export type Checked = { claims: Claim[]; thrown_out: string[]; reader: "model" | "rules"; label: string; problem: string };
export type Slot = { reviewer: string; case_type: string; order: ("ai" | "usual")[] };
