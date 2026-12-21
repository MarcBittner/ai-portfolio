export type Row = Record<string, string | number>;
export interface Check { id: string; ok: boolean; text: string }
export interface Step { step: string; planner?: string; tier?: string; plan?: Record<string, unknown>; tool?: string; sql?: string; rows?: number; ms: number }
export interface AskResult {
  question: string; planner: string; tier: string; note: string; answer: string; refused: boolean;
  rows: Row[]; sql: string | null; trace: Step[]; checks: Check[]; plan: Record<string, unknown>;
}
export interface Catalog {
  metrics: { name: string; label: string; unit: string; description: string; sql: string }[];
  dimensions: { name: string; values: string[] }[];
}
export interface EvalReport {
  passed: number; total: number; rate: number; gate: number; gate_ok: boolean;
  cases: { q: string; ok: boolean; why: string; answer: string }[];
}
export interface Standard { id: string; rule: string; how: string }
