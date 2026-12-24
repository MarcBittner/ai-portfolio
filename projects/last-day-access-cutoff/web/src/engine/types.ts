export type Kind = "identity" | "app" | "token" | "shared" | "forward" | "device";
export type Tool = "entra" | "exchange" | "intune" | "google" | "manual";

export interface Handover {
  what: string;
  by: "leaver" | "it";
  minutes: number;
  ifMissed: string;
}

/** One way a leaver can still reach company data. All times are minutes. */
export interface Way {
  id: string;
  name: string;
  kind: Kind;
  /** Members whose health information can be reached this way. 0 means none. */
  records: number;
  /** Found in the log and nobody has counted its members: records is then a placeholder of 1. */
  uncounted?: boolean;
  signIn: "sso" | "password" | null;
  removal: "none" | "creates" | "removes";
  removalMinutes: number;
  /** null: the session has no time limit. */
  sessionMinutes: number | null;
  /** null: there is no manual step that closes this way. */
  handsOn: number | null;
  /** An app whose removed account also ends this key or rule. */
  closesWith: string | null;
  /** Minutes after leaving until the device is next online. null: unknown. */
  onlineIn: number | null;
  handover: Handover | null;
  tool: Tool;
  step: string;
  later: string;
  onChecklist: boolean;
}

/** Minutes after the leaving time at which each manual step was finished. */
export type Finishes = Record<string, number>;

export interface Run {
  now: number;
  done: Finishes;
  handed: string[];
  retryAt: Record<string, number>;
  /** Ways the log showed open after we called them closed: only a new manual step counts. */
  forced: string[];
  /** Handovers that were finished only after the way had closed. */
  late: Loss[];
  trail: TrailEntry[];
}

export interface TrailEntry { at: number; wayId: string; type: Step["type"]; outcome: "done" | "failed" | "reopened" }

export interface Step {
  id: string;
  wayId: string;
  type: "prep" | "cut" | "handover";
  start: number;
  finish: number;
  handoverFirst: boolean;
}

export interface Loss {
  wayId: string;
  text: string;
  /** null: it cannot be done any more, someone else has to pick it up. */
  from: number | null;
  to: number | null;
}

export interface Plan {
  prep: Step[];
  steps: Step[];
  finishes: Finishes;
  losses: Loss[];
  /** Last moment at which a way to member records closes, leaving out those nobody can time. */
  lastClose: number;
  overrun: number;
  /** Ways to member records that no step can close before the limit. */
  floors: string[];
  /** Ways to member records with no known end, even after the plan. */
  unknown: string[];
  helper: string[] | null;
  handsOnMinutes: number;
  /** Members x hours, summed over ways that do close. */
  recordHours: number;
}
