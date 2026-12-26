export type Basis = "signed" | "asked" | "guess";
export type CellState = "holds" | "ownWork" | "smallScale" | "stale" | "neverShown" | "retest" | "unstable" | "failed";
export type Call = "take" | "next" | "later" | "late" | "fix" | "stop";

export interface Commit { id: string; on: string; by: string; summary: string; files: string[]; byAgent?: boolean }
export interface Criterion { id: string; text: string; area: string; platforms: string[]; sessions: number; watches: string[]; must: boolean; supportHours: number; choice?: string | null }
export interface Run { id: string; name: string; criteria: string[]; platforms: string[]; sessions: number; commit: string; on: string; pass: boolean; result: string; testBy: string; reviewedBy?: string | null }
export interface Check { id: string; name: string; criteria: string[]; platforms: string[]; sessions: number; hours: number; lab: string | null; labDays: number; kind: string }
export interface Fix { id: string; name: string; criteria: string[]; hours: number; touches: string[] }
export interface Capability {
  id: string; name: string; about: string; demand: { yearly: number; basis: Basis; source: string };
  commits: Commit[]; criteria: Criterion[]; runs: Run[]; checks: Check[]; fixes: Fix[]; waiting: Commit[];
}
export interface Workspace {
  today: string; opening: string; nextOpening: string; closedDays: string[]; hoursPerDay: number; hourlyCost: number;
  labs: { id: string; name: string }[]; capabilities: Capability[];
}

export interface Cell { criterion: string; platform: string; state: CellState; reason: string; runId: string | null; brokenBy: string | null; file: string | null }
export interface CriterionView { id: string; state: CellState; ticked: boolean; cells: Cell[] }
export interface Plan {
  fixes: string[]; checks: string[]; startNow: string[]; carried: string[]; fixHours: number; checkHours: number; supportHours: number; days: number; tailDays: number;
  busiestLab: string | null; busiestLabDays: number; hours: number;
}
export interface Waiting { commit: string; verdict: string; reason: string; reopens: string[]; extraHours: number; extraDays: number }
export interface CapabilityView {
  id: string; call: Call; reason: string; ticked: number; proved: number; total: number; criteria: CriterionView[]; plan: Plan | null; blocked: string[];
  ready: string | null; lastMerge: string | null; daysShort: number; lever: string | null; expected: number; waitCost: number; costToReady: number;
  lostToAgents: number; lostToPeople: number; waiting: Waiting[];
}
export interface Review { chosen: string | null; headline: string; because: string[]; workingDays: number; capabilities: CapabilityView[] }
export interface NoteRun { criterion: string | null; platforms: string[]; sessions: number | null; commit: string | null; on: string | null; pass: boolean | null; result: string; testBy: string | null }
export interface NoteReading { run: NoteRun; source: "model" | "rules"; why: string; missing: string[] }
