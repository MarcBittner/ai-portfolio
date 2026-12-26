export type Level = "review" | "hold";
export type Condition = { signal: string; op: ">=" | "<="; value: number };
export type Rule = {
  id: string; name: string; threat: string; asked: Level; hours_per_case: number;
  draft: Condition[]; running: { level: Level; conditions: Condition[] } | null;
};
export type Settings = { analysts: number; case_hours: number; open_wait_h: number; hold_bar: number; review_bar: number };
export type Desk = { settings: Settings; rules: Rule[]; csv: string | null; file: string | null };
export type Signal = { id: string; label: string; unit: string; about: string };
export type Start = {
  settings: Settings; rules: Rule[]; signals: Signal[]; levels: Record<string, string>; max_conditions: number;
};
export type Account = {
  account: string; week: number; appeal: string; result: "cheat" | "cleared" | "unchecked";
  taken_usdt: number | null; [signal: string]: string | number | null;
};
export type Proof = {
  right: number; wrong: number; unchecked: number; first_right: number; first_wrong: number; overturned: number;
  floor: number | null; accounts: Account[];
};
export type Action = "release" | "keep" | "lower" | "stop" | "fix" | "wait" | "blocked";
export type RuleResult = {
  id: string; problem: string | null; proven: "shadow" | Level; best: "shadow" | Level; changed: boolean;
  proof: Proof | null; hours: number; money: number; running_hours: number; running_money: number; sql: string | null;
  advice: { action: Action; level: Level | null; why: string };
};
export type Result = {
  capacity: number; rules: RuleResult[]; now: { hours: number; money: number };
  plan: { hours: number; money: number; ids: string[] };
  records: { accounts: number; learning: [number, number]; judging: [number, number]; weeks: number };
};
export type Offer = { id: string; name: string; hours: number; money: number };
export type Refusal = { message: string; kind?: "proof" | "hours" | "input"; offers?: Offer[]; file?: boolean };
export type Tightened = { conditions: Condition[]; reached: boolean; learning: { right: number; wrong: number; floor: number } };
