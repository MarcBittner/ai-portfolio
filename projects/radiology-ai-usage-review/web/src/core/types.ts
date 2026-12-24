/** Times are minutes since 1970 as written in the log; days are whole days since 1970. */
export interface Study {
  id: string;
  acquired: number;
  device: string;
  description: string;
  age: number;
  source: string;
  sent: number | null;
  result: number | null;
  status: string;
  urgent: boolean;
  opened: number | null;
  signed: number | null;
  reader: string;
}

export interface Settings {
  include: string;
  exclude: string;
  minAge: number;
  target: number;
  reviewDay: number;
  windowDays: number;
  daysAvailable: number;
  freezeFrom: number | null;
  freezeTo: number | null;
  promisedMinutes: number;
  displayOpenRate: number;
}

export const STEPS = ["not_sent", "no_result", "late", "not_opened"] as const;
export type Step = (typeof STEPS)[number];
export type Outcome = Step | "used";

export type Dimension = "description" | "device" | "source" | "hours";

export interface Segment {
  dimension: Dimension;
  value: string;
}

export interface Cause {
  step: Step;
  segment: Segment;
  total: number;
  lost: number;
  restTotal: number;
  restLost: number;
  /** Other values that pick out the same studies, so the log cannot tell which one is to blame. */
  sameAs: Segment[];
  reason: string;
  onset: Onset | null;
}

export type Onset = { kind: "first_seen"; day: number } | { kind: "changed"; day: number; before: number; after: number };

export interface ReaderRate {
  reader: string;
  total: number;
  opened: number;
}

export type FixKind = "route" | "reject" | "speed" | "access" | "display" | "training";

export interface Fix {
  id: string;
  kind: FixKind;
  step: Step;
  title: string;
  why: string;
  ask: string;
  owner: string;
  leadDays: number;
  yourDays: number;
  trustChange: boolean;
  segment: Segment | null;
  readers: string[];
  /** Share of the affected studies lost now, and expected once the fix is in. */
  lossNow: number;
  lossAfter: number;
}
