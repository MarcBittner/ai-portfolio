export interface Evidence { action: string; detail: string; before: number; after: number }
export interface Factor {
  id: string; name: string; side: "platform" | "customer"; seconds: number; alone: number;
  actions: number; onPath: number; fix: string; evidence: Evidence[];
}
export interface Step { action: string; start: number; queue: number; transfer: number; work: number; factor: string }
export interface Build { actions: number; hits: number; observed: number }
export interface Result {
  verdict: "ours" | "theirs" | "both" | "none" | "unclear";
  headline: string; base: Build; slow: Build; delta: number; replayAll: number; replayNone: number;
  residual: number; platform: number; customer: number;
  confidence: "high" | "medium" | "low" | "partial";
  factors: Factor[]; subsets: number[]; path: Step[]; warnings: string[]; reply: string;
}
export interface Problem { error: string; code: string; file?: "baseline" | "slow"; complete?: number }
