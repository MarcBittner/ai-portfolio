export const CRAFTS = ["Producers", "Creative technologists", "Engineers", "Designers", "Reviewers"] as const;
export const REVIEWERS = 4;
/** Launch preparation is connection, sign-off and handover: producers and engineers. */
export const PREP_CRAFTS = [0, 2];

export type Says = "green" | "amber" | "red";
export type Way = "hold" | "check";

export interface Part {
  key: string;
  name: string;
  /** Share of test cases that must pass, in percent. */
  bar: number;
  outputs: number;
  minutes: number;
  /** Share of the fee, in percent, that waits when this part is held. */
  share: number;
  ways: Way[];
  rounds: { round: number; passed: number; cases: number }[];
}

export interface Job {
  name: string;
  work: string;
  signed: boolean;
  says: Says;
  promised: string;
  fixed: boolean;
  fee: number;
  lateCost: number;
  roundDays: number;
  prepDays: number;
  approvalDays: number;
  /** Rounds the team estimated. Used only while there are fewer than two test rounds. */
  planned: number;
  /** Days of each craft that one round takes, in the order of CRAFTS. */
  need: number[];
  parts: Part[];
}

export interface Crew {
  /** Days a week, in the order of CRAFTS. */
  days: number[];
  rate: number[];
  lead: number[];
}

export interface Studio {
  monday: string;
  jobs: Job[];
  crew: Crew;
}

export interface Plan {
  /** Signed work, first to be given people first. */
  order: string[];
  ways: Record<string, Way>;
  /** Freelancers booked, in the order of CRAFTS. */
  freelance: number[];
}

/** Rounds the reader expects for a part, in place of the forecast. */
export type Expected = Record<string, number>;
