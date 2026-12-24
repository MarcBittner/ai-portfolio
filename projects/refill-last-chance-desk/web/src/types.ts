export type MeasureId = "statin" | "ras" | "diabetes";
export type Status = "secured" | "open" | "lost" | "out";
export type Rule = "overlap" | "hospital" | "reversal";

export interface Question {
  claims: string; members: string; stays: string; client: string;
  today: string; per_day: number; lead: number; goals: Partial<Record<MeasureId, number>>;
}
export interface Row {
  member: string; measure: MeasureId; name: string; status: Status; why: string;
  pdc: number; best: number; worst: number; missed: number; allowed: number;
  runs_out: string | null; last_refill: string | null; one_fill_90: string | null; in_time: boolean;
}
export interface Call {
  member: string; call_on: string | null; call_by: string; last_refill: string; soon: boolean; measures: Row[];
}
export interface MeasureSum {
  id: MeasureId; name: string; members: number; secured: number; open: number; lost: number;
  goal: number; best: number; needed: number; reachable: boolean; saved: number;
}
export interface Worked { reached: number; calls: number; wasted: number }
export interface ClientRow {
  member: string; measure: MeasureId; name: string; theirs: number; ours: number;
  cause: "rules" | "fill" | "unknown"; off: Rule[]; skip: string; text: string; flips: boolean;
}
export interface Answer {
  today: string; week_end: string; measures: MeasureSum[]; calls: Call[]; others: Row[]; notes: string[];
  totals: {
    members: number; to_call: number; open: number; secured: number; lost: number; out: number; this_week: number;
    under_but_lost: number; over_but_open: number; urgent: number; watch_days: number; ours: Worked; usual: Worked;
  };
  client: null | { rows: ClientRow[]; same: number; compared: number; absent: string[]; groups: [string, number][] };
}
export interface Run { from: string; to: string }
export interface FillBar extends Run { rx: string; drug: string; day: string; supply: number }
export interface View { name: string; first: string; pdc: number; covered: Run[]; hospital: Run[]; gaps: Run[]; fills: FillBar[] }
export interface TimelineData {
  member: string; measure: MeasureId; name: string; today: string; end: string; last_refill: string | null; goal: number;
  views: View[]; reversed: { rx: string; drug: string; day: string; supply: number }[]; projection: number[];
}
