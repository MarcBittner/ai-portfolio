export type Level = "P1" | "P2" | "P3" | "P4" | "P5";
export type Side = "caller" | "us" | "provider";

export type RuleId =
  | "missing"
  | "not-countable"
  | "arithmetic"
  | "handoff"
  | "reopen"
  | "downgrade"
  | "hold-reason"
  | "hold-not-asked"
  | "hold-after-reply";

/** Rules that change what the clock reads. The order is the order in which a clock is explained. */
export const CLOCK_RULES: RuleId[] = ["handoff", "reopen", "downgrade", "hold-reason", "hold-not-asked", "hold-after-reply"];
export const ALL_RULES: RuleId[] = ["missing", "not-countable", "arithmetic", ...CLOCK_RULES];

export interface HistoryEvent {
  at: number;
  user: string;
  side: Side;
  field: "short_description" | "priority" | "state" | "hold_reason" | "assignment_group" | "comments";
  value: string;
  line: number;
}

export interface Ticket {
  number: string;
  title: string;
  events: HistoryEvent[];
  /** Why this history cannot be judged, or null when it can. */
  unusable: string | null;
}

export interface ReportRow {
  provider: string;
  number: string;
  level: Level;
  minutes: number;
  met: boolean;
}

export interface CreditTier {
  below: number;
  percent: number;
}

export interface LevelTerms {
  hours: number;
  allDay: boolean;
  credits: CreditTier[];
}

export interface ServiceCalendar {
  timezone: string;
  days: number[];
  fromMinute: number;
  toMinute: number;
  holidays: Set<string>;
}

export interface ProviderTerms {
  name: string;
  service: string;
  groups: string[];
  monthlyFee: number;
  capPercent: number;
  reportReceived: string;
  disputeDays: number;
  calendar: ServiceCalendar;
  pauseReasons: string[];
  reopenDays: number;
  lowVolume: { below: number; missesAllowed: number } | null;
  levels: Partial<Record<Level, LevelTerms>>;
  failedMonthsBefore: Partial<Record<Level, number>>;
  planAfter: number | null;
  clauses: Partial<Record<RuleId, string>>;
}

export interface Contract {
  month: string;
  timezone: string;
  currency: string;
  providers: ProviderTerms[];
}

export interface Problem {
  source: "contract" | "history" | "report";
  line: number | null;
  message: string;
}
