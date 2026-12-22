export type Agent = "planner" | "analyst" | "writer" | "checker";

export type GoalId = "revenue-by-region" | "orders-by-product" | "regions-that-fell";

export interface Goal {
  id: GoalId;
  text: string;
  metric: "revenue" | "orders";
  groupBy: "region" | "product";
  onlyFallers: boolean;
}

export interface Row {
  name: string;
  current: number;
  previous: number;
  changePct: number;
}

export interface Table {
  metric: "revenue" | "orders";
  groupBy: "region" | "product";
  rows: Row[];
  total: Row;
}

export type RuleId = "total-first" | "show-change" | "name-leader" | "no-hype";

export interface Rule {
  id: RuleId;
  note: string;
}

export interface CheckResult {
  id: string;
  label: string;
  passed: boolean;
  detail: string;
}

export type RunEvent =
  | { type: "agent"; agent: Agent; message: string }
  | { type: "handoff"; from: Agent; to: Agent; carries: string }
  | { type: "table"; table: Table }
  | { type: "draft"; attempt: number; text: string; source: "simulated" | "live" }
  | { type: "checks"; attempt: number; results: CheckResult[] }
  | { type: "done"; run: Run };

export interface Attempt {
  text: string;
  results: CheckResult[];
}

export interface Run {
  goalId: GoalId;
  seed: number;
  status: "published" | "held";
  table: Table;
  attempts: Attempt[];
}
