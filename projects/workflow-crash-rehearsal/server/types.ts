export const FIELDS = ["phone", "hours", "website", "offer"] as const;
export type Field = (typeof FIELDS)[number];
export type Changes = Partial<Record<Field, string>>;
export type Listing = { name: string } & Record<Field, string>;

/** What separates the production version from the prototype. The steps are the same. */
export const GUARDS = ["journal", "keys", "lookup", "ask", "check", "version"] as const;
export type Guard = (typeof GUARDS)[number];
export type Guards = Record<Guard, boolean>;
export const guards = (on: boolean): Guards => Object.fromEntries(GUARDS.map((g) => [g, on])) as Guards;

export type Step = "read" | "approve" | "record" | "post" | "proof" | "email";
export type Fault = "down" | "cut" | "invents" | "edited" | "kill-before" | "kill-after" | "lost" | "refused";

export interface Scenario {
  step: Step;
  fault: Fault;
}

const CALL: Fault[] = ["kill-before", "kill-after", "lost", "refused"];
export const SCENARIOS: Scenario[] = [
  ...(["down", "cut", "invents", "kill-after"] as Fault[]).map((fault) => ({ step: "read" as Step, fault })),
  ...(["kill-before", "edited"] as Fault[]).map((fault) => ({ step: "approve" as Step, fault })),
  ...(["record", "post", "proof", "email"] as Step[]).flatMap((step) => CALL.map((fault) => ({ step, fault }))),
];

export interface Work {
  request: string;
  listing: Listing;
  /** What the request asks for, as read and checked before the rehearsal. */
  changes: Changes;
}

export interface Job {
  run: string;
  world: string;
  db: string;
  request: string;
  guards: Guards;
  /** What a person says about an email that nobody can look up. Used once the run has stopped and asked. */
  decision?: Decision;
  resumed?: boolean;
}

export type Decision = "sent" | "send";
export type Finish = { state: "finished" } | { state: "asks"; why: string } | { state: "failed"; why: string };

export type Verdict = "right" | "asks" | "twice" | "missing" | "wrong";

export interface Entry {
  at: number;
  who: "worker" | "outside" | "fault";
  text: string;
}

export interface Outcome {
  scenario: Scenario | null;
  verdict: Verdict;
  why: string;
  log: Entry[];
  kills: number;
  left: { listing: Listing; posts: number; proofs: number; emails: number; reviews: number };
}
