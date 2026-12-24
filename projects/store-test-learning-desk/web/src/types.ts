export type Rules = { split: boolean; case_studies: boolean; few_orders: boolean; sharing: boolean };
export type Store = {
  name: string; vertical: string; shared: boolean; assumed: boolean;
  monthly_visitors: number; conversion: number; order_value: number; margin: number;
};
export type Evidence = {
  test_id: string; store: string; vertical: string; ended: string; source: string; shared: boolean; raw: number | null;
  visitors_a: number; orders_a: number; visitors_b: number; orders_b: number; split_p: number;
  used: boolean; reason: string; warning: string; weight: number; points: number; play?: string;
};
export type Row = {
  play: string; exposure: number; build_days: number; status: "test" | "ship" | "rerun" | "drop"; own_tests: string[];
  uplift: number; low: number; high: number; p_better: number; library_uplift: number; library_wins: number;
  gain: number; net: number; smallest_visible: number; evidence: Evidence[];
};
export type Desk = { stores: Store[]; store: Store; rows: Row[]; library_pick: Row | null; tests: Evidence[]; model: boolean };
export type Move = { store: string; own: boolean; before: number; after: number; low: number; high: number; p_better: number };
export type Learned = {
  test_id: string; play: string; store: string; used: boolean; reason: string; warning: string; shared: boolean;
  raw: number | null; split_p: number; moves: Move[];
};
export type Check = { name: string; ok: boolean; detail: string };
export type Note = { text: string; source: "model" | "rule"; why: string; checks: Check[]; rejected: { text: string } | null };
export type Replay = {
  verdict: "release" | "shadow" | "blocked" | "too_little"; scored: number; text: string;
  checks: { name: string; state: "pass" | "open" | "fail"; detail: string }[];
  methods: { name: string; miss: number; bias: number }[];
  rows: { test_id: string; store: string; play: string; actual: number; library: number; learner: number;
    low: number; high: number; inside: boolean }[];
};
export type Counts = { planned_visitors: number; visitors_a: number; orders_a: number; visitors_b: number; orders_b: number };
export type StoreEdit = Partial<Pick<Store, "monthly_visitors" | "conversion" | "order_value" | "margin">>;
export type PlayEdit = { exposure?: number; build_days?: number };
