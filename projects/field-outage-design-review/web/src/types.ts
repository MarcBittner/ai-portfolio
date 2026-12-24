export type FixId = string;
export type Files = { firmware: string; terraform: string; sql: string };
export type Facts = {
  pilotFleet: number; launchFleet: number; unreachableMin: number; databaseDownMin: number; catchUpMin: number;
  otherConnections: number; batchFixedMs: number; rowMs: number; bulkRowMs: number; rowsPerSec: number; bulkRowsPerSec: number;
  loadTestClass: string; firmwareFrozen: boolean;
};
export type Cost = { days: number; monthly: number };
export type Costs = { dayRate: number; fixes: Record<FixId, Cost> };
export type Program = { id: string; name: string; product: string; files: Files; facts: Facts };
export type FixInfo = { id: FixId; title: string; team: "FIRMWARE" | "CLOUD" | "BACKEND" };
export type Start = { samples: Program[]; fixes: FixInfo[]; costs: Costs };

export type State = "OK" | "WATCH" | "FAILS";
export type Stage = { id: string; title: string; has: string; needs: string; state: State; where: string };
export type Finding = { blocks: boolean; title: string; detail: string; where: string };
export type Point = { second: number; onDevices: number; inQueue: number; gone: number };
export type DrillId = "NORMAL_DAY" | "CLOUD_UNREACHABLE" | "DATABASE_DOWN";
export type Outcome = {
  result: { drill: DrillId; outageStartS: number; outageEndS: number; endS: number; points: Point[] };
  passes: boolean; text: string; holdsUpTo: number;
};
export type Review = {
  ready: boolean; headline: string; summary: string; path: Stage[]; findings: Finding[]; drills: Outcome[]; defaults: string[];
};
export type FixChange = { fix: FixId; change: string };
export type ReviewReply = { review: Review; files: Files; diff: string; applied: FixChange[]; available: FixChange[] };
export type Plan = {
  status: "ALREADY_READY" | "FOUND" | "NONE" | "OUT_OF_TIME";
  steps: { fix: FixId; change: string; without: string }[];
  days: number; monthly: number; firstYear: number; tried: number; stillFails: string | null;
  promise: { unreachableMin: number; fixes: FixId[]; firstYear: number } | null;
  promiseCutShort: boolean;
};
export type Problem = { error: string; file?: string | null; line?: number | null };
