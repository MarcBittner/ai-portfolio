export type Verdict = "expected" | "issue" | null;

export interface Monitor {
  table: string;
  metric: string;
  agg: string;
  unit: string;
  sensitivity: number;
  status: "alert" | "healthy";
  open: number;
  recent: number;
  latest: number;
  spark: number[];
}

export interface FeedbackSummary {
  expected: number;
  issue: number;
  hint: string | null;
}

export interface Anomaly {
  id: string;
  table: string;
  metric: string;
  date: string;
  day: number;
  value: number;
  expected: number;
  z: number;
  direction: "high" | "low";
  verdict: Verdict;
}

export interface Detail {
  table: string;
  metric: string;
  unit: string;
  sensitivity: number;
  saved_sensitivity: number;
  days: string[];
  values: number[];
  lower: number[];
  upper: number[];
  expected: number[];
  threshold: number;
  anomalies: Anomaly[];
}

export interface Blame {
  segment: string;
  value: number;
  expected: number;
  delta: number;
  share: number;
}

export interface RootCause {
  id: string;
  date: string;
  summary: string;
  segments: Blame[];
}
