export type AgentName = "coordinator" | "triage" | "history" | "scheduler" | "quoter" | "writer";

export interface Event {
  seq: number;
  /** Virtual milliseconds since the run started, so a three-hour wait costs nothing to demonstrate. */
  at: number;
  agent: AgentName;
  kind: "spawn" | "model" | "tool" | "retry" | "fallback" | "blocked" | "crash" | "resume" | "timer" | "done" | "memory";
  text: string;
  key?: string;
  result?: unknown;
  costUsd?: number;
}

export interface Faults {
  toolTimeout: boolean;
  modelOutage: boolean;
  workerCrash: boolean;
  rogueTool: boolean;
}

export const NO_FAULTS: Faults = { toolTimeout: false, modelOutage: false, workerCrash: false, rogueTool: false };

export interface Inbound {
  id: string;
  title: string;
  channel: "call" | "text";
  from: string;
  message: string;
  longRunning?: boolean;
}

export interface Draft {
  text: string;
  tier: string;
  label: string;
}

export type Ask = (system: string, user: string, maxTokens: number) => Promise<Draft>;

export interface Outcome {
  intent: string;
  urgent: boolean;
  customer: string;
  slot: string | null;
  quoteUsd: number | null;
  reply: string;
  replySource: string;
  handedToPerson: boolean;
}
