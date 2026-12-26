export const SEVERITIES = ["Critical", "High", "Medium", "Low"] as const;
export const HOME_ZONE = "America/New_York";

export interface Alert {
  id: string;
  client: string;
  /** Minutes since Monday 00:00 on the Eastern wall clock of the week in the log. */
  wall: number;
  opened: number;
  severity: number;
  rule: string;
  entity: string;
  minutes: number;
  incident: boolean;
  pickedUp: number | null;
}

export interface Client {
  name: string;
  planned: boolean;
  usOnly: boolean;
  fee: number;
  platformCost: number;
  target: number;
  sla: [number, number, number, number];
  renewal: string;
}

export interface Shift {
  name: string;
  site: string;
  us: boolean;
  zone: string;
  start: number;
  hours: number;
  /** Monday first, on the site's own calendar. */
  days: boolean[];
  heads: number;
  rate: number;
}

export interface Settings {
  queueMinutes: number;
  criticalAllowed: number;
  marginFloor: number;
  creditPct: number;
  deepCreditPct: number;
  moveAllowance: number;
  tuneCost: number;
  onCallRate: number;
  onCallDelay: number;
  nightRate: number;
  leadMove: number;
  leadOnCall: number;
  leadUsHire: number;
  leadOtherHire: number;
}

export const DEFAULTS: Settings = {
  queueMinutes: 50,
  criticalAllowed: 0,
  marginFloor: 35,
  creditPct: 5,
  deepCreditPct: 10,
  moveAllowance: 120,
  tuneCost: 900,
  onCallRate: 22,
  onCallDelay: 10,
  nightRate: 70,
  leadMove: 1,
  leadOnCall: 1,
  leadUsHire: 8,
  leadOtherHire: 6,
};

export interface Book {
  /** Monday of the week in the log, as YYYY-MM-DD. */
  logWeek: string;
  alerts: Alert[];
  clients: Client[];
  shifts: Shift[];
}

export interface Plan {
  move: { shift: number; minutes: number } | null;
  group: { client: string; rule: string; window: number } | null;
  night: "none" | "on-call" | "staffed";
  hire: number | null;
  hold: string[];
}

export const NO_CHANGE: Plan = { move: null, group: null, night: "none", hire: null, hold: [] };

export type Cause = "nobody" | "us-only" | "busy";
