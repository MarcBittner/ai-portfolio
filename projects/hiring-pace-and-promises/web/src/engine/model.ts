export type Role = "engineer" | "manager";
export type Level = "senior" | "mid" | "junior";

export interface Person {
  id: string;
  team: string;
  role: Role;
  level: Level;
  place: string;
  cleared: boolean;
  /** First week the person is no longer there; null when nobody expects them to go. */
  leaves: number | null;
}

export interface Start {
  id: string;
  team: string;
  role: Role;
  level: Level;
  place: string;
  cleared: boolean;
  /** Weeks after the plan's Monday. */
  week: number;
  signed: boolean;
}

export interface Commitment {
  id: string;
  name: string;
  team: string;
  /** The week whose Friday is the last day on which it still counts as kept. */
  due: number;
  /** Engineer-weeks still to do. */
  effort: number;
  cleared: boolean;
  held: boolean;
}

export interface Rules {
  buddyWeeks: number;
  buddyShare: number;
  perBuddy: number;
  sharedHours: number;
  rampWeeks: number;
  noBuddyStretch: number;
  reports: number;
  managerSettles: number;
  interviewLoad: number;
  leadWeeks: number;
  clearanceWeeks: number;
}

export interface Team {
  name: string;
  /** Engineer-weeks a week spent on on-call and upkeep. */
  upkeep: number;
}

export interface Plan {
  /** ISO date of a Monday. */
  monday: string;
  targetWeek: number;
  teams: Team[];
  people: Person[];
  starts: Start[];
  commitments: Commitment[];
  rules: Rules;
}

/** A buddy cannot give more than the whole week. */
export const buddyFits = (r: Pick<Rules, "perBuddy" | "buddyShare">) => r.perBuddy * r.buddyShare <= 1;

export const DEFAULT_RULES: Rules = {
  buddyWeeks: 12,
  buddyShare: 0.25,
  perBuddy: 1,
  sharedHours: 4,
  rampWeeks: 24,
  noBuddyStretch: 1.5,
  reports: 8,
  managerSettles: 4,
  interviewLoad: 2,
  leadWeeks: 12,
  clearanceWeeks: 20,
};

export const INTERVIEW_WEEKS = 4;
export const NOTICE_WEEKS = 4;
/** Forecasts stop here; later than this reads as "not within three years". */
export const HORIZON = 156;
/** The planner does not look for a start week beyond this. */
export const LAST_START = 78;
