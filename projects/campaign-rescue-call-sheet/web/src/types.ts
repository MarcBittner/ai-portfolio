export type Work = "Paid" | "Creator" | "Content" | "Community";
export type Status = "green" | "amber" | "red";

export interface Lane {
  id: string;
  platform: string;
  work: Work;
  weeklySpend: number;
  weeklyActions: number;
  moneyOpen: number;
  moneyBooked: number;
  weeklyCeiling: number;
  weeklyHours: number;
  mustKeep: boolean;
}

export interface Campaign {
  id: string;
  name: string;
  client: string;
  team: string;
  goal: string;
  release: string;
  target: number;
  toDate: number;
  annualFee: number;
  approvalDays: number;
  lateLift: number;
  status: Status;
  viewsTrend: number;
  lanes: Lane[];
}

export interface Team {
  name: string;
  freeHours: number;
}

export interface Rules {
  minSaving: number;
  handoverLoss: number;
  hourFloor: number;
  minLiveDays: number;
  laterWeight: number;
  work: Record<Exclude<Work, "Community">, { days: number; hours: number }>;
}

export interface Portfolio {
  callDate: string;
  campaigns: Campaign[];
  teams: Team[];
  rules: Rules;
}

export interface Move {
  from: string;
  to: string;
  amount: number;
  gain: number;
}

export interface Option {
  key: string;
  open: string[];
  stop: string[];
  moves: Move[];
  setupHours: number;
  freedHours: number;
  forecast: number;
  after: number;
  value: number;
  urgent: number;
  score: number;
}

export interface TeamHours {
  name: string;
  free: number;
  setup: number;
  freed: number;
  lends: number;
  borrows: number;
  short: number;
}

export interface Plan {
  choices: Record<string, Option>;
  teams: TeamHours[];
  value: number;
  shortBy: number;
  brokenPins: string[];
}
