export interface Team { name: string; engineers: number; runWeeks: number }

export type Evidence = "estimate" | "finance" | "pilot";

export interface Work {
  name: string;
  sponsor: string;
  claim: number;
  evidence: Evidence;
  cashOnce: number;
  cashYear: number;
  weeks: Record<string, number>;
  quarters: 1 | 2;
  mustBy: 0 | 1 | 2;
  optionOf: string;
  needs: string;
  fixes: string;
  removes: number;
}

export interface Incident {
  id: string;
  date: string;
  showedIn: string;
  cause: string;
  team: string;
  hours: number;
  stopped: number;
}

export interface Arm { files: number; minutes: number; sd: number; errors: number }

export interface Pilot {
  work: string;
  without: Arm;
  withTool: Arm;
  casesYear: number;
  dollarsHour: number;
  costError: number;
  costCase: number;
}

export interface Settings {
  horizon: 4 | 8;
  weeksPerEngineer: number;
  weekCost: number;
  stopCost: number;
  estimatePct: number;
  logWeeks: number;
  /** Dollars committed to contract engineers. They come off the worth of every plan. */
  contract: number;
}

export interface Data {
  teams: Team[];
  work: Work[];
  incidents: Incident[];
  pilots: Pilot[];
  settings: Settings;
}

/** now = done this quarter, next = done next quarter, span = starts now and takes both. */
export type Slot = "now" | "next" | "span" | "none";
export type Lock = "promise" | "out";
export type Locks = Record<string, Lock>;
