export type Trigger = { kind: "slow" | "pods" | "spike"; factor: number; seconds: number };

export type Case = {
  manifests: string;
  rate: number;
  service_ms: number;
  client_tries: number;
  client_timeout_s: number;
  client_backoff_s: number;
  good_within_s: number;
  slots_per_pod: number | null;
  slo: number;
  pod_cost: number;
  act_after: number;
  trigger: Trigger;
};

export type Series = { start: number[]; arrived: number[]; good: number[]; calls: number[]; waiting: number[] };
export type Outcome = { recovered: boolean; recovery_s: number | null; trigger_end: number; bad: number; series: Series };
export type Layer = { name: string; source: string; tries: number; per_try: number | null; timeout: number | null; retries_on: string };

export type Look = {
  layers: Layer[];
  pool: { name: string; pods: number; slots_per_pod: number; backlog_per_pod: number; capacity: number };
  cap: { connections: number; pending: number | null } | null;
  caller: string;
  callers: number;
  ready_s: number;
  calls_on_paper: number;
  calls_per_request: number;
  safe_rate: number;
  minutes_to_empty: number;
  budget_used: number;
  notes: string[];
  outcome: Outcome;
};

export type Way = {
  key: "wait" | "roll" | "restart" | "scale" | "shed";
  recovered: boolean;
  recovery_s: number | null;
  lost: number;
  counted_s: number;
  share: number | null;
  seconds: number | null;
  pods: number | null;
  patch: string | null;
  outcome: Outcome;
};

export type Window = { floor: number; ceiling: number; timeout: number; capacity: number; connections: number | null; pending: number | null };

export type Fix = {
  key: "cap" | "edge" | "budget" | "pods";
  recovered: boolean;
  recovery_s: number | null;
  lost: number;
  calls_per_request: number;
  manifests: string | null;
  pods: number | null;
  cost: number;
  per_proxy: Record<string, number>;
  window: Window | null;
  recommended: boolean;
  why_not: string | null;
  outcome: Outcome | null;
};

export type Measured = {
  when: string;
  where: string;
  slow_s: number;
  after_s: number;
  scale: number;
  runs: { capped: boolean; start: number[]; measured: number[]; worked: number[]; replayed: number[] }[];
};
