export type Value = number | boolean | string;
export type Condition = { signal: string; op: ">=" | "<=" | "is"; value: Value };
export type Rule = { id: string; name: string; action: "verify" | "block"; conditions: Condition[] };
export type Change = { kind: "set"; rule: Rule } | { kind: "remove"; rule_id: string };
export type Verdict = "ship" | "wait" | "stop";
export type Assumptions = Record<
  "user_value" | "give_up" | "check_pass" | "check_cost" | "window_days" | "lockout_cap" | "loss_cap" | "min_groups", number>;
export type Step = { key: string; label: string; amount: number };
export type Gate = {
  key: string; label: string; value: number; low: number | null; high: number | null; limit: number;
  status: "pass" | "unsure" | "fail";
};
export type Group = {
  accounts: number; phones: number; payouts: number; cashouts: number; partner: string; outcome: string; effect: number; share: number;
};
export type Totals = { fraud_loss: number; locked_out: number; lost_users: number; cost: number };
export type Result = {
  verdict: Verdict; reason: string; text: string; stamp: string | null; author: string; live_version: number;
  live: Totals; proposed: Totals; bridge: Step[]; gates: Gate[]; groups: Group[];
  change: { net_saving: number; fraud_loss: number; locked_out: number; lost_users: number };
  evidence: { groups: number; blind: number; changed: number; days: number; judged: number; open: number; rows: number; span: number };
};
export type Idea = { rule: Rule; text: string; reason: string; idea?: string; source: "model" | "search" };
export type Ideas = { ideas: Idea[]; rejected: Idea[]; note: string; source: "model" | "search" };
export type Held = {
  cashout_id: string; account_id: string; amount: number; phone: string; accounts_on_phone: number; release: boolean; real: boolean;
};
export type Alarm = {
  kind: "fault" | "attack"; rule_id: string; rule_name: string; limit: number; at: string; hits: number;
  signal: { label: string; history_max: number; now: number; share: number; independent: boolean } | null; held: Held[];
  release_count: number; release_amount: number; avoided_real: number; fix: Rule | null;
};
export type Day = { date: string; total: number; stopped: number; hits: Record<string, number>; acted: Record<string, number | null> };
export type Week = {
  scenario: string; version: number; total: number; stopped: number; days: Day[]; limits: Record<string, number>;
  names: Record<string, string>; alarm: Alarm | null; released: { count: number; amount: number; kept: number } | null;
};
export type Proposal = { id: string; author: string; title: string; pitch: string; rule: Rule; text: string; in_live: boolean };
export type Version = { n: number; change: string; author: string; approver: string; reason: string; at: string; rules: string[] };
export type State = {
  live: number; policy: (Rule & { text: string })[]; week: Week | null; versions: Version[]; proposals: Proposal[];
  signals: Record<string, { label: string; kind: "number" | "flag" | "text" }>; actions: Record<Rule["action"], string>;
  approvers: string[]; scenarios: Record<string, string>; defaults: Assumptions; labels: Record<keyof Assumptions, string>; partners: string[];
};
export type Queue = {
  live: number; today: Totals; verdicts: { id: string; verdict: Verdict; reason: string; claimed: number; net_saving: number }[];
};
