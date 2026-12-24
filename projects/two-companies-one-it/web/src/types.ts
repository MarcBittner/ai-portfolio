export type System = {
  id: string; name: string; side: "A" | "B"; function: string; annual_cost: number; contract_end: string;
  notice_days: number; term_months: number; seats: number; clinics: number; mfa: boolean; patient_data: boolean;
  baa: boolean; records: number; records_archived: number; move_hours: number; wait_days: number; needs: string[];
  repoint_hours: number; status: "live" | "moved" | "off"; notice: "none" | "sent"; bridge_months: number;
  repoint_early: boolean;
};
export type Usage = {
  name: string; people: number; clinics: Record<string, number>; last: string; recent_people: number;
  recent_early: number; recent: { person: string; clinic: string; at: string }[];
};
export type SignIns = { read_for: string; rows: number; systems: Record<string, Usage>; unlisted: Usage[] };
export type Workspace = {
  as_of: string; name_a: string; name_b: string; headcount: number; team_hours: number; lost_weeks: string[];
  contractor_hours: number; contractor_weeks: number; contractor_rate: number; staff_rate: number;
  minutes_per_person: number; spare_days: number; bridge_uplift_pct: number; protect: string[];
  decisions: Record<string, string>; systems: System[]; sign_ins: SignIns | null;
};
export type Patch = { set?: Partial<Workspace>; systems?: Record<string, Partial<System>> };
export type Check = { ok: boolean; text: string; blocking: boolean };
export type Item = {
  id: string; hours: number; clinics: number; contract_end: string; notice_by: string; locked_money: number;
  work_done: string; off: string; outcome: "ends" | "renews" | "bridged" | "gap"; money: number; paid_until: string;
  gap_days: number; slack_days: number; why: string; work: string[]; checks: Check[];
};
export type Decision = {
  kind: string; system: string; name: string; verdict: string; title: string; why: string; due: string | null;
  money: number; urgent: boolean; ways: boolean;
};
export type Candidate = {
  id: string; unfit: string[]; run_cost: number; left_on_others: number; move_cost: number; people_to_move: number;
  total: number;
};
export type Choice = {
  function: string; systems: string[]; survivor: string; recommended: string; reason: string; overridden: boolean;
  candidates: Candidate[];
};
export type Overview = {
  summary: {
    yearly_before: number; yearly_after: number; per_person_before: number; per_person_after: number; avoided: number;
    waste: number; contractor: number; clinic_days: number; retiring: number; last_off: string | null; proven: boolean;
  };
  decisions: Decision[]; order: string[]; items: Record<string, Item>; choices: Choice[];
  people: Record<string, number>; notes: string[];
};
export type Way = {
  key: string; title: string; detail: string; patch: Patch; off: string; money_change: number; clinic_days: number;
  slack_days: number | null; side_effects: string[]; best: boolean;
};
export type WaysOut = { system: string; name: string; why: string; ways: Way[]; unavailable: { title: string; reason: string }[] };
export type Memo = {
  title: string; opening: string; items: { heading: string; text: string; by: "model" | "rules" }[]; closing: string;
  source: string; note: string; rejected: string[];
};
