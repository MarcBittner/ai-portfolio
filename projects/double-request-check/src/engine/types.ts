export type Who = "A" | "B";
export type Mode = "alone" | "together" | "twice" | "resent";

/** What a reader sends: a handler, its tables, the rules that must hold and two requests. */
export interface Job {
  code: string;
  setup: string;
  rules: string;
  a: unknown;
  b: unknown;
}

export interface LogLine {
  who: Who;
  kind: "step" | "waits" | "resumes" | "answer" | "dies";
  text: string;
  detail: string;
}

export interface Answer {
  request: string;
  status: number;
  body: unknown;
}

export interface OrderResult {
  picks: string;
  log: LogLine[];
  answers: Answer[];
  broken: { rule: string; rows: unknown[] }[];
  waited: boolean;
  errorCodes: string[];
  steps: number;
}

export interface ModeResult {
  orders: number;
  broken: number;
  waits: number;
  errors: number;
  errorCodes: string[];
  complete: boolean;
  /** The failure with the fewest switches between the requests, else an order where somebody waited, else the first. */
  example?: OrderResult;
}

export type Verdict = "broken" | "errors" | "incomplete" | "holds";

export interface CheckResult {
  verdict: Verdict;
  modes: Record<Mode, ModeResult>;
  /** Database steps and outside calls of one undisturbed request. */
  steps: number;
  ms: number;
}

/** The reader's input is at fault; the message is shown as it is. */
export class InputError extends Error {}
