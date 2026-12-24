export type Connector = "approved" | "open" | "none";

export interface Claim {
  task: string;
  team: string;
  claim: string;
  hours: number;
  start: number;
  connector: Connector;
}

export interface Row {
  task: string;
  person: string;
  week: number;
  items: number;
  minutes: number;
  returned: number;
  ai: number;
}

/** What counts as a regular user: AI on `share` percent of items, in `weeks` of the last four weeks. */
export interface Standard {
  share: number;
  weeks: number;
}

export type Verdict = "proven" | "unproven" | "costs" | "unjudged";

export interface Step {
  label: string;
  hours: number;
}

export interface GroupMeans {
  n: number;
  minutesBefore: number;
  minutesNow: number;
  returnedBefore: number;
  returnedNow: number;
  goodBefore: number;
  goodNow: number;
  changes: number[];
}

export interface Finding {
  task: string;
  team: string;
  claims: Claim[];
  start: number;
  connector: Connector;
  claimed: number;
  verdict: Verdict;
  reason: string;
  holds: number;
  low: number;
  high: number;
  /** Minutes saved per finished item, with its 90% range. */
  perItem: number;
  perItemLow: number;
  perItemHigh: number;
  goodItems: number;
  bridge: Step[];
  regular: number;
  lapsed: number;
  notStarted: number;
  leftOut: number;
  itemsLapsed: number;
  itemsNotStarted: number;
  users: GroupMeans | null;
  others: GroupMeans | null;
  trend: { week: number; users: number; people: number }[];
}

export type Override = "auto" | "must" | "skip";
export type ActionKind = "spread" | "winback" | "stop" | "rework" | "measure";

export interface PlanSettings {
  hours: number;
  keepComparison: boolean;
  comeBack: number;
  sessionHours: number;
  clinicHours: number;
  overrides: Record<string, Override>;
}

export interface Action {
  id: string;
  task: string;
  team: string;
  kind: ActionKind;
  cost: number;
  people: number;
  sessions: number;
  /** Expected hours per four weeks after 1, 2, ... sessions; null when there is no proof to rank by. */
  gains: number[] | null;
  blocked: boolean;
}

export interface Picked {
  action: Action;
  sessions: number;
  people: number;
  cost: number;
  gain: number | null;
}

export interface Plan {
  picked: Picked[];
  left: { action: Action; why: string }[];
  used: number;
  gain: number;
  overspend: number;
}
