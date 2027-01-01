export type Files = Record<string, string>;
export type Level = "hold" | "condition" | "ship" | "unknown";

export interface Worst { at: string; offered: number; served: number; cause: string }
export interface ServiceTrack {
  pods: number[]; ready: number[]; offered: number[]; served: number[]; lost: number; worst: Worst | null;
}
export interface Job { planned: string; started: string | null; finished: string | null; failed: string | null }
export interface Replay {
  times: string[]; usable: number[]; used: Record<string, number[]>; refused: number[];
  services: Record<string, ServiceTrack>; jobs: Record<string, Job>; first_refused: string | null;
}
export interface Row {
  name: string; how: string; pods: number; per_pod: number; connections: number; via: string | null; rollout: number;
}
export interface Budget {
  limit: number; reserved: number; other: number; usable: number; ceiling: number; free: number;
  rollout_service: string | null; rollout_extra: number; rows: Row[];
}
export interface Fix {
  id: string; title: string; change: string; why_not: string | null; level: Level | null; reasons: string[];
  notes: string[]; files: Files | null; breaks_at: number | null; tried_to: number | null;
}
export interface Report {
  verdict: { level: Level; headline: string; reasons: string[] };
  budget: Budget | null; replay: Replay | null; fixes: Fix[]; breaks_at: number | null; tried_to: number | null;
  before: { ceiling: number; usable: number; reasons: string[] } | null;
  notes: string[]; traffic: number; comment: string;
}
export interface Step { at: string; fix: string }
export interface Live extends Replay {
  steps: { fix: string; at: string; finished: string | null; text: string }[];
  recovered_at: string | null; failures: string[]; lost: number; lost_idle: number;
}
