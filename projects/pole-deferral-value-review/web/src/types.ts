export interface Problem {
  kind: string; message: string; file?: string; fix?: string; row_count?: number;
  rows?: { row: number; column: string; value: string }[];
}
export interface Amount { poles: number; dollars: number; value: number }
export interface Step { key: string; label: string; poles: number; dollars: number }
export type ValueName = "agreed" | "proven" | "used" | "booked";
export interface MatchCounts {
  id: number; position: number; hand: number; ambiguous: number; none: number; not_matched: number; plan_not_in_poles: number;
}
export interface Summary {
  sample: boolean; steps: Step[]; values: Record<"planned" | "proven" | "used" | "booked", Amount> & { agreed: Amount | null };
  still_open: Amount; on_paper: Amount; spent_anyway: Amount; before_result: Amount; no_order: Amount;
  reinforced: Amount & { cost: number };
  sentence: string; quarter: string; review_date: string;
  read: { poles: number; plan: number; orders: number }; match: MatchCounts;
  timing: { match_seconds: number; check_seconds: number }; poles_checked: number;
  contract: { target_date: string | null; planned_rows: number; planned_checked: number; results_days: number; on_time: number; dated: number };
  visits: { visits: number; open_amount: number; visits_for_80: number }; late_loaded: boolean;
}
export interface Visit {
  input: string; text: string; unit: string; others: string[]; also_record: string[];
  keep_at: number | null; replace_at: number | null;
}
export interface Row {
  pole_id: string; circuit: string | null; district: string; planner: string; planned_year: number; cost: number; reason: string;
  decision: "keep" | "replace" | "measure"; measured: boolean; low: number; high: number; at_least: number; source: string;
  result_date: string | null; order_id: string | null; order_type: string | null; state: string | null; changed_date: string | null;
  due_date: string | null; new_date: string | null; used: boolean; booked: boolean; proven: boolean; still_open: boolean;
  spent_anyway: boolean; value_proven: number; value_used: number; visit?: Visit;
}
export interface Load { name: string; height_ft: number; wind_lb: number; wind_moment: number; steady_moment: number }
export interface PoleInput { input: string; name: string; unit: string; low: number; high: number; source: string; date: string | null }
export interface Pole {
  pole_id: string; check: { decision: Row["decision"]; measured: boolean; low: number; high: number; at_least: number; source: string };
  links: Record<"light" | "heavy" | "limit", { name: string; url: string }>;
  facts: { circuit: string | null; district: string | null; length_ft: number; pole_class: string; species: string; year_set: number;
    construction_grade: string; elevation_ft: number; result_date: string | null };
  ledger: Row | null; loads: Load[] | null; visit: Visit | null;
  height_ft: number; rule: { name: "light" | "heavy"; round_psf: number; flat_psf: number; ice_in: number; wind_mph: number };
  strength: number; factor: number; wind_at_limit: number | null; ground_diameter_in: number; shell_in: number; inputs: PoleInput[];
}
export interface UnmatchedOrder {
  order_id: string; pole_ref: string; circuit: string; district: string; state: string; how: string; reason: string; candidates: string[];
}
export interface Unmatched {
  orders: UnmatchedOrder[]; plan: { pole_id: string; row: number; cost: number; reason: string }[];
}
export interface Group { district: string; planner: string; poles: number; dollars: number; value: number; oldest_due: string | null }
export interface Quarter {
  quarter: string; signed_on: string; closed_through: string; discount_rate: number;
  signed: Record<ValueName, { poles: number; value: number }>; restated: Record<ValueName, { poles: number; value: number }>;
  reasons: string[];
}
export interface Assumptions {
  values: Record<string, number | string | null>; limits: Record<string, [number, number]>; ranges: string[]; joining: string[]; rules: { read_on: string };
}
export interface Late {
  file: string; rows: number; value_change: number;
  changed: { order_id: string; pole_id: string; district: string; planner: string; was: string; now: string; changed_date: string | null;
    was_booked: boolean; signed_in: string | null; value_change: number }[];
}
export interface Circuit { circuit: string; points: [number, number][]; open: [string, number, number][] }
export interface FileColumns {
  name: string; rows: number; columns: string[]; first: string[][]; suggested: Record<string, string>;
  fields: { name: string; need: "" | "always" | "loads" }[];
}
