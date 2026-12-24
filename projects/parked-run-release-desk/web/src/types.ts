export type Status = "fails" | "safe" | "ends" | "unknown" | "already" | "restarted";

export interface Failure {
  finding: string;
  kind: string;
  state: string;
  message: string;
  route: string[];
  caughtBy: string;
  sent: unknown;
  needs: unknown;
}

export interface Run {
  id: string;
  name: string;
  machine: string;
  state: string;
  started: string;
  ends: string | null;
  older: boolean;
  status: Status;
  certain: boolean;
  why: string;
  failures: Failure[];
  calls: { state: string; function: string; code: string; was: string }[];
}

export interface Option {
  option: string;
  label: string;
  cost: string;
  works: boolean;
  still: string;
  causes: string[];
  window: string | null;
}

export interface Finding {
  id: string;
  kind: string;
  target: string;
  state: string;
  message: string;
  runs: string[];
  newRuns: string[];
  open: boolean;
  chosen: string | null;
  causedBy: string | null;
  options: Option[];
  advice: string | null;
}

export interface Fix {
  finding: string;
  option: string;
}

export interface Report {
  verdict: "hold" | "by_hand" | "go";
  headline: string;
  because: string;
  exportedAt: string;
  window: string;
  open: number;
  count: Record<Status, number>;
  runs: Run[];
  findings: Finding[];
  unjudged: string[];
  rollback: {
    everything: { clean: boolean; problems: string[] };
    workflow: { clean: boolean; problems: string[] };
    unjudged: string[];
  } | null;
  edits: { finding: string; title: string; code: string; until: string | null }[];
  fixes: Fix[];
  runbook: string[];
  note: string;
}

export interface Files {
  plan: string;
  contracts: string;
  runs: string;
}
