export type Level = "associate" | "trained" | "lead";
export type Anchor = "open" | "close" | "truck" | "carrier_am" | "carrier_pm";
export type Edge = { anchor: Anchor; minutes: number };
export type DayKind = "truck" | "plain" | "weekend";

export type Step = {
  id: string; name: string; driver: "fixed" | "floor_units" | "cartons" | "orders" | "sold";
  share: number; fixed_minutes: number; minutes_per_unit: number; carries: boolean; who: Level;
  handheld: boolean; crew_min: number; crew_max: number; start_from: Edge; finish_by: Edge;
  after: string[]; needs: string[]; days: "every" | "truck"; protected: boolean; keep: number;
};
export type Routine = { name: string; steps: Step[] };
export type Store = { name: string; truck_days: number } & Record<string, string | number>;
export type Assumptions = Record<string, number>;
export type Scenario = {
  routine: Routine; stores: Store[]; assumptions: Assumptions; hours_budget: number; live_within_days: number;
};

export type Value = {
  accuracy_before: number; accuracy_after: number; short_before: number; short_after: number; orders: number;
  shorts_saved: number; gain_shorts: number; gain_sales: number; count_hours: number; count_labour: number;
  extra_labour: number; other_cost: number; net: number;
};
export type Option = {
  id: string; label: string; detail: string; passes: boolean; lead_days: number; extra_hours: number;
  cost: number; value: Value;
};
export type Evaluation = {
  status: "go" | "fragile" | "no"; why: string; today: string[]; complete: boolean; options: Option[];
  days: { kind: DayKind; name: string; per_week: number; fits: boolean; breaks_at: string[] }[];
  bad: { kind: DayKind; name: string; text: string; breaks_at: string[] }[];
};
export type Advice = { picks: { store: string; option: string; reason: string }[]; as_is_ready: number };

export type Part = { step: string; start: number; end: number };
export type PlanStep = {
  id: string; name: string; protected: boolean; handheld: boolean; minutes: number; window: [string, string];
  start: number | null; end: number | null; crew: number | null; locked_until: string[]; stale: string[]; lost: string;
};
export type Plan = {
  day: string; situation: string; open: number; close: number; steps: PlanStep[]; cover: number[];
  people: { name: string; role: Level; start: number; end: number; absent: boolean; parts: Part[] }[];
  cover_gap: string[]; missed_breaks: string[]; handhelds: number; fits: boolean; holds: boolean; proven: boolean; verdict: string;
};
export type Released = {
  cards: { store: string; change: string; detail: string; live_from_day: number; days: number }[];
  held: string[]; csv: string; routine: string;
};
