export type FactId = "ops" | "tiv" | "coast" | "roof" | "sprinklers" | "losses";
export type Value = string | number;
export type Route = "Quote" | "Refer" | "Decline";
export type Facts = Record<FactId, Value>;

export interface Doc {
  title: string;
  from: "broker" | "carrier" | "outside" | "own file";
  /** ISO date the document speaks for (for a loss run, the valuation date). null: none given. */
  date: string | null;
  lines: string[];
}

export interface Reading {
  fact: FactId;
  value: Value;
  doc: number;
  /** The line of the document this was read from, word for word. */
  quote: string;
  /** The agent's own confidence, 0 to 100. null: the reader gives none. */
  conf: number | null;
}

export interface Submission {
  id: string;
  insured: string;
  place: string;
  asOf: string;
  docs: Doc[];
  readings: Reading[];
  /** What the file audit found. Absent for a submission the reader pasted. */
  truth?: Facts;
  audit?: string;
  /** Under the rule in use, an underwriter confirmed the agent's wrong value for this fact. */
  waved?: { fact: FactId; seconds: number };
}

export interface Limits {
  coastMiles: number;
  roofYears: number;
  coastTiv: number;
  authorityTiv: number;
  fireLoadTiv: number;
  lossesRefer: number;
  lossesDecline: number;
}

export interface Rule {
  lowConfidence: boolean;
  threshold: number;
  disagree: boolean;
  stale: boolean;
  lossDays: number;
  otherDays: number;
  brokerOnly: boolean;
  ask: "every" | "decisive";
  confirmDeclines: boolean;
}

export interface Guardrails {
  maxWrong: number;
  maxPer10: number;
}

export type Doubt = "missing" | "disagree" | "lowConfidence" | "stale" | "brokerOnly";
export type Answers = Partial<Facts>;
