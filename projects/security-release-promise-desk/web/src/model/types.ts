export type Kind = "feature" | "security" | "reliability" | "velocity";
export type Delivery = "cloud" | "self-hosted" | "air-gapped";

export interface Person {
  id: string;
  team: string;
  writes: string[];
  approves: string[];
  /** Mondays of the weeks this person is on call. */
  onCall: string[];
  away: { from: string; to: string }[];
}

export interface Work {
  id: string;
  title: string;
  team: string;
  area: string;
  kind: Kind;
  owner: string;
  /** Writing days left. 0 means it is already waiting for approval. */
  days: number;
  /** Days in `days` that only pay for giving the work to somebody else. */
  handover?: number;
  review: number;
  /** The service whose error budget a bad merge would spend. */
  service: string;
  after: string;
  customer: string;
  delivery: Delivery;
  importDays: number;
  due: string;
  fixed: boolean;
}

export interface Service { name: string; target: number }
export interface Outage { service: string; date: string; minutes: number }

export interface Rules {
  today: string;
  cuts: string[];
  holidays: string[];
  soakDays: number;
  coachingDays: number;
  handoverDays: number;
  /** Least share of planned days that must go to security and reliability, in percent. */
  floor: number;
  services: Service[];
  outages: Outage[];
}

export interface Coaching { person: string; mentor: string; area: string }

export interface Plan {
  people: Person[];
  /** In priority order: the first row goes first. */
  work: Work[];
  rules: Rules;
  coaching: Coaching[];
  stopped: Work[];
}

export type Change =
  | { type: "first"; id: string }
  | { type: "owner"; id: string; to: string }
  | { type: "stop"; id: string }
  | { type: "swap"; a: string; weekA: string; b: string; weekB: string }
  | { type: "coach"; person: string; mentor: string; area: string }
  | { type: "redate"; id: string; due: string }
  | { type: "outage"; service: string; date: string; minutes: number }
  | { type: "out"; person: string; from: string; to: string };

export type Doing =
  | { is: "write" | "review"; item: string }
  | { is: "coach" | "oncall" | "away" | "free" };

export type Step =
  | "write" | "review" | "wait-owner" | "wait-approver" | "wait-work" | "frozen" | "wait-release" | "import";

export interface Fate {
  id: string;
  /** One entry per working day from today to the day before or of arrival. */
  steps: Step[];
  /** Working-day numbers, null when it does not happen inside the horizon. */
  merged: number | null;
  arrives: number | null;
  release: string | null;
  /** Last working day it can merge and still arrive in time. -1: no release is left. */
  lastMerge: number | null;
  late: number;
  missed: boolean;
}

export interface Run {
  days: string[];
  fates: Map<string, Fate>;
  doing: Map<string, Doing[]>;
}
