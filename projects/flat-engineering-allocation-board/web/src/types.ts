export type Plan = { people: Record<string, string>; lanes: Record<string, number> };
export type Row = {
  id: string; name: string; risk: string; why_risk: string; points: number; weeks_left: number;
  engineers: string[]; lanes: number; lanes_idle: number; review_hours: number; review_capacity: number;
  weekly_points: number; weeks_needed: number | null; on_track: boolean; note: string;
};
export type Forecast = { initiatives: Row[]; on_track: number; total: number; idle_lanes: number; single_owner: string[] };
export type Finding = { standard: string; control: string; fix: string };
export type Change = Record<string, string> & { team: string; title: string };
export type Standards = { changes: (Change & { findings: Finding[] })[]; blocked: number; conflicts: string[] };
export type Fields = Record<string, { label: string; options: Record<string, string> }>;
export type Decision = { id: number; reason: string; on_track: number; created: string };
export type Board = { plan: Plan; forecast: Forecast; standards: Standards; fields: Fields; max_lanes: number; decisions: Decision[] };
export type Note = { text: string; source: string; checked: string };
export type Verdict = { findings: Finding[]; conflicts: string[] };
