export type StepId = "customer" | "po" | "item" | "quantity" | "date";
export type Mode = "alone" | "confirm" | null;
export type Shape = "hand" | "rule" | "rule+model" | "model";
export type Rule = { kind: "item" | "date"; customer: string | null; written: string | null; enter: string };
export type Money = { volume: number; hourly: number; slip: number; model_price: number };
export type StepMoney = { minutes: number; confirm: number; mistake: number; rule_keep: number; model_keep: number };
export type State = {
  rules: Rule[];
  opened: { month: number; rules: Rule[] }[];
  money: Money;
  steps: Record<StepId, StepMoney>;
};
export type Route = { answered: number; wrong: number; right: number; worst: number };
export type Way = { shape: Shape; way: string; says: string; per_order: number; month: number; clerk_minutes: number };
export type Priced = {
  shape: Shape; rule_mode: Mode; model_mode: Mode; hand_share: number; month: number; hand_month: number; n: number;
  says: string; why: string[]; needed: { who: string; more: number | null } | null;
  rule: Route; rest: Route; model: Route; options: Way[];
};
export type Step = Priced & { id: StepId; name: string; plain: string; way: string; mistake_is: string };
export type Repeated = {
  kind: "item" | "date"; customer: string; name: string; written: string; enter: string; orders: string[]; model_too: number;
};
export type Plan = {
  months: { index: number; name: string; orders: number; state: "proof" | "practice" | "unopened" }[];
  proven: boolean; basis: string[]; orders: number; steps: Step[];
  changed: { step: StepId; name: string; was: string; now: string }[];
  repeated: Repeated[]; unopened: number[]; rules: { rule: Rule; says: string }[];
  totals: { hand: number; plan: number; hand_minutes: number; plan_minutes: number; model_wrong: number; plan_wrong: number };
  sheet: string;
};
export type Grade = "right" | "wrong" | "handed";
export type OrderRow = {
  id: string; received: string; from: string; subject: string; body: string; customer: string; desk: string;
  rule: string; rule_grade: Grade; rule_why: string; model: string; model_grade: Grade; model_why: string;
};
export type Trial = {
  says: string; step: StepId; orders: number; month_before: number; month_after: number; way_before: string; way_after: string;
  changes: Record<"fixed" | "stopped" | "broken" | "asked", OrderRow[]>;
};
export type ReadResult = {
  rows: { id: StepId; name: string; who: string; value: string; why: string; state: "alone" | "confirm" | "hand" }[];
  model_used: boolean; model_wanted: boolean; note: string;
};
export type Setup = {
  accounts: { id: string; name: string }[]; items: { code: string; name: string; box: number }[]; months: string[];
  money: Money; steps: Record<StepId, StepMoney>; model_connected: boolean;
  samples: { label: string; sender: string; received: string; body: string }[];
};
