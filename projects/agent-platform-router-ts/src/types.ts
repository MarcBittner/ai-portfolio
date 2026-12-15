export type TaskClass = "classify" | "summarize" | "reason";
export type Objective = "cost" | "quality" | "latency";

export interface Completion {
  text: string;
  inTokens: number;
  outTokens: number;
  tier?: string;
}

export interface Completer {
  id: string;
  complete(prompt: string, opts: { maxTokens: number; visitor: string }): Promise<Completion>;
}

export interface ModelProfile {
  id: string;
  label: string;
  usdPerMTokIn: number;
  usdPerMTokOut: number;
  typicalMs: number;
  quality: Record<TaskClass, number>;
  backend: "gateway" | "bedrock" | "offline";
}

export interface RouteRequest {
  prompt: string;
  task?: TaskClass;
  objective?: Objective;
  maxTokens?: number;
  visitor?: string;
  breakModels?: string[];
  dryRun?: boolean;
}

export interface Attempt {
  model: string;
  ok: boolean;
  error?: string;
  ms: number;
}

export interface RouteResult {
  id: number;
  ok: boolean;
  blocked: boolean;
  rule?: string;
  task: TaskClass;
  objective: Objective;
  ranking: { model: string; score: number }[];
  attempts: Attempt[];
  model?: string;
  text?: string;
  inTokens: number;
  outTokens: number;
  costUsd: number;
  ms: number;
  tier?: string;
}
