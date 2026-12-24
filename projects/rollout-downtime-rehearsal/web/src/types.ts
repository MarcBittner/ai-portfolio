export type Status = "ship" | "wait" | "hold";
export type Phase = "starting" | "booting" | "waiting" | "warming" | "cold" | "serving" | "stopping" | "crashed";
export type Outcome = "healthy" | "never_ready" | "errors";

export interface Facts {
  rps_per_pod: number;
  pull_s: number;
  boot_s: number;
  warm_s: number;
  cold_percent: number;
  warm_path: string;
  on_sigterm: "drain" | "exit";
  slow_s: number;
  slow_percent: number;
  propagation_s: number;
  db_pool: number;
  db_max: number;
  db_other: number;
  accept_failed: number;
  traffic: number[];
}

export interface Release {
  outcome: Outcome;
  error_percent: number;
  rollback: boolean;
  threshold_percent: number;
  window_s: number;
  rollback_takes_s: number;
}

export interface PullRequest {
  id: string;
  number: number;
  title: string;
  live: string;
  proposed: string;
  facts: Facts;
  boot_log: string;
  status_by_hour: Status[];
}

export interface Finding {
  id: string;
  title: string;
  evidence: string;
  fix: string | null;
  helps: "this" | "next";
  blocker: boolean;
  saves: number;
  saves_next: number;
}

export interface Second {
  t: number;
  capacity: number;
  lost: Record<string, number>;
}

export interface Pod {
  number: number;
  version: "old" | "new";
  spans: { phase: Phase; from: number }[];
  to: number;
  routed: number | null;
  sigterm: number | null;
  left: number | null;
}

export interface Rehearsal {
  name: string;
  rps: number;
  verdict: { status: Status; title: string; reason: string };
  hours: { hour: number; rps: number; ok: boolean; failed: number }[];
  findings: Finding[];
  result: {
    lost: Record<string, number>;
    failed: number;
    requests: number;
    completed: boolean;
    finished_at: number | null;
    rolled_back_at: number | null;
    least_capacity: number;
    peak_connections_wanted: number;
    seconds: Second[];
    pods: Pod[];
    events: { t: number; kind: "info" | "good" | "bad"; text: string }[];
  };
  notes: string[];
  diff: string[];
}

export interface BootTimes {
  boot_s: number;
  warm_s: number;
  listening_line: string;
  warm_line: string | null;
}
