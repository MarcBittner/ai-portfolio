export type Change =
  | { kind: "timeout"; step: string; ms: number; journey: string | null }
  | { kind: "attempts"; step: string; max: number }
  | { kind: "early"; step: string }
  | { kind: "model"; step: string; model: string };

export type Named = Change & { label: string; team: string };

export type Journey = {
  name: string; promise_ms: number; on_time_pct: number; n: number; late: number; allowed: number;
  time: "holds" | "misses" | "unproven"; p50: number; p95: number; provable_ms: number | null;
  handover_pct: number; max_handover_pct: number; cost: number; max_cost_usd: number | null; ok: boolean; why: string[];
};

export type StepRow = {
  step: string; team: string; calls: number; own_p95: number; budget_ms: number | null; inside_budget: boolean;
  late_wait: number; late_failed: number; needs: string[] | null;
  new_budgets: { journey: string; ms: number; beside: boolean }[];
};

export type Row = {
  step: string; team: string; depth: number; start: number; end: number; failed: boolean; cut: boolean;
  attempt: number | null; waited: [number, number][];
};
export type Drawing = { end: number; failed: boolean; rows: Row[]; hidden: number };

export type Analysis = {
  verdict: "go" | "no" | "refused"; refusals: string[]; idle: string[]; today: Journey[]; journeys: Journey[];
  changes: Named[]; steps: StepRow[]; budget_totals: Record<string, { total: number; inside_pct: number; late_inside: number }>;
  layers: { outer: string; inner: string; most_calls: number }[];
  examples: Record<string, Record<string, { before: Drawing; after: Drawing }>>;
  requests: number; unmatched: number; rollback: Record<string, number>; choices: Named[]; skipped: Record<string, number>;
};

export type Search = {
  tested: number; holding: number; already: boolean; cut_short: boolean;
  best: { changes: Named[]; teams: string[] }[];
  closest: { changes: Named[]; why: string[] } | null;
  alone: (Named & { ok: boolean; refused: boolean; why: string[] })[];
};

export type Decision = {
  markdown: string; verdict: string; note: { text: string; written_by: "model" | "rules"; source: string; check: string };
};
