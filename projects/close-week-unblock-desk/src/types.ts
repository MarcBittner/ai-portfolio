export type Waiting = "a decision" | "a code review" | "production access" | "a product answer" | "a vendor";
export type Risk = "low" | "medium" | "high";
export type Strategy = "cleanup" | "check-first" | "unique-key";

export interface Option {
  id: string;
  name: string;
  days: number;
  risk: Risk;
  riskNote: string;
  debtDays: number;
}

export interface Followup { task: string; engineer: string; days: number }

export interface Blocker {
  id: string;
  title: string;
  engineer: string;
  waitingOn: Waiting;
  hoursWaiting: number;
  firms: number;
  yourHours: number;
  story: string;
  ask: string;
  options: Option[];
  behind: Followup[];
}

export interface Decision { blockerId: string; optionId: string; reason: string; evidence: string; at: string }

export interface Ranked { blocker: Blocker; score: number; daysBehind: number }

export interface Line { task: string; engineer: string; days: number; finishDay: number | null; ships: boolean }

export interface Plan {
  daysLeft: number;
  lines: Line[];
  load: { engineer: string; days: number }[];
  firmsCovered: number;
  firmsAtRisk: number;
  debtDays: number;
}

export interface State { daysLeft: number; queue: Ranked[]; decisions: Decision[]; plan: Plan }

export interface Trial {
  strategy: Strategy;
  delivered: number;
  stored: number;
  duplicates: number;
  overstatedCents: number;
}
