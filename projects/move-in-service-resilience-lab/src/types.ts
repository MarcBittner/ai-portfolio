export const TASKS = ["power", "internet", "insurance", "filters", "pest"] as const;
export type Task = (typeof TASKS)[number];
export type TaskStatus = "done" | "deferred";

export interface PartnerPort {
  call(task: Task, moveInId: string, idempotencyKey: string): Promise<{ ref: string }>;
}

export interface RunConfig {
  count: number;
  outage: Task | "none";
  lostReply: boolean;
  breaker: boolean;
  idempotency: boolean;
  seed: number;
}

export interface TaskOutcome {
  task: Task;
  status: TaskStatus;
  attempts: number;
  reason?: string;
}

export interface MoveInOutcome {
  id: string;
  ms: number;
  tasks: TaskOutcome[];
}

export interface RunReport {
  config: RunConfig;
  moveIns: number;
  completed: number;
  partial: number;
  tasksDone: number;
  tasksDeferred: number;
  independentTaskRate: number;
  p50: number;
  p95: number;
  p99: number;
  partnerCalls: number;
  duplicateCharges: number;
  breakerTrips: number;
  shortCircuited: number;
  peakInFlight: number;
  inFlightLimit: number;
  wallMs: number;
  histogram: { upTo: number; count: number }[];
  perPartner: { task: Task; calls: number; failures: number; breaker: string }[];
}

export interface Adr {
  id: string;
  title: string;
  decision: string;
  nfr: string;
  target: string;
  measured: string;
  met: boolean;
  causedBy: string;
}
