export type Choice = "plan" | "must" | "hold";
export type Item = { id: string; text: string; choice: Choice };
export type Cost = { build: number; adopt: number };
export type State = { weeks: number; costs: Record<string, Cost>; projects: Item[] };
export type Fix = { id: string; name: string; what: string; shared: boolean };
export type Sample = State & { fixes: Fix[] };

export type Hop = { from: string; to: string; carries: string[]; fields: string[]; auth: string };
export type FullHop = Hop & { approval: string; smallest_group: number; team_says: string };
export type Finding = {
  rule: string; at: string; title: string; basis: string; text: string; path: Hop[]; label_wrong: boolean;
};
export type Component = { id: string; name: string; kind: string; run_by: string; runs_in: string[]; agreement: boolean };
export type Design = {
  name: string; hours: number; clients: number; data_stays_in: string[]; components: Component[]; flows: FullHop[];
  findings: Finding[]; unknown_fields: string[];
};
export type Shown = { id: string; error: string; options: string[] } & Design;

export type Row = {
  id: string; name: string; hours: number; choice: Choice; decision: "go" | "wait" | "hold"; weeks: number | null;
  fixes: string[]; why: string;
};
export type Control = {
  id: string; built: boolean; could_use: string[]; build_weeks: number;
  hours_if_built?: number | null; users?: string[]; only_way_for?: string[]; weeks_once?: number; weeks_alone?: number;
};
export type Step = { weeks: number; hours: number; build: string[]; joins: string[]; drops: string[] };
export type Plan = {
  weeks: number; feasible: boolean; hours: number; weeks_used: number; build: string[]; projects: Row[];
  controls: Control[]; alone: { hours: number; weeks_used: number; live: string[] } | null; more: Step | null;
  less: Step | null; musts_cost_hours: number; musts_need_weeks?: number | null;
};
export type Tried = { design: Design; closed: Finding[]; opened: Finding[]; left: Finding[] };
export type Note = {
  source: "model" | "rules"; label: string; reason: string; opening: string; ask: string;
  projects: { name: string; decision: string; line: string }[];
};
