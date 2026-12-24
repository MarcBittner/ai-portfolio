export type Decision = "no_gap" | "build" | "practice" | "job_aid" | "fix" | "fix_then_build" | "not_ready";
export type Status = "shown" | "ruled_out" | "unsettled" | "tangled" | "not_tested";

export interface Evidence {
  cause: string; direction: "for" | "against"; quote: string; speaker: string; own_work: boolean;
  source: "rules" | "model"; keep: boolean;
}
export interface TrainingRequest {
  id: string; title: string; sponsor: string; ask: string; metric: string; target: number; audience: number;
  course_hours: number; seat_minutes: number; miss_cost: number; must_do: boolean; csv: string; notes: string;
  evidence: Evidence[] | null; labels: Record<string, string>; fixes: Record<string, { text: string; owner: string }>;
}
export interface Settings { capacity_hours: number; job_aid_hours: number; practice_hours: number }
export interface Option {
  key: string; label: string; status: Status; why: string; closes: number; low: number; high: number; diff: number | null;
  raw_yes: number | null; raw_no: number | null; like_yes: number | null; like_no: number | null;
  people_yes: number; people_no: number; held_equal: string[]; said_for: number; said_against: number;
}
export interface Step { kind: string; text: string; owner: string; people: string[] }
export interface Assessment {
  id: string; title: string; rate: number; target: number; gap: number; people: number; decision: Decision;
  headline: string; reason: string; main_cause: string | null; options: Option[]; next_steps: Step[];
  evidence: Evidence[]; asks: string[]; asked_hours: number; design_hours: number; held: boolean; reached: number;
  seat_hours_asked: number; seat_hours: number; value: number; value_sum: string;
}
export interface Queue {
  assessments: Assessment[]; items: { id: string; hours: number; fits: boolean | null; value_per_hour: number }[];
  asked: number; backed: number; held: number; capacity: number; left: number; seat_hours_saved: number;
}
export interface FollowUp { kind: "sheet" | "table"; text: string }
export interface Sample { requests: TrainingRequest[]; follow_ups: Record<string, FollowUp>; settings: Settings; model: boolean }
export interface Reading { evidence: Evidence[]; asks: string[]; refused: { quote: string; why: string }[]; reader: string; used_model: boolean }
export interface Reply { text: string; writer: string; check: string; used_model: boolean }
