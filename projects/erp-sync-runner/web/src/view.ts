export interface Attempt { number: number; ok: boolean; message: string; waitedMs: number }
export interface Step { name: string; attempts: Attempt[] }
export interface Run {
  id: number; pipeline: string; at: string; status: string; steps: Step[];
  applied: number; unchanged: number; held: number; rejected: number;
}
export interface Issue {
  id: number; pipeline: string; externalId: string; code: string; tier: string;
  amount: number; status: "held" | "rejected"; reason: string;
}

export const money = (n: number) => `$${n.toFixed(2)}`;

export const retries = (run: Run) => run.steps.reduce((sum, s) => sum + s.attempts.length - 1, 0);

export const counts = (run: Run) =>
  `${run.applied} written, ${run.unchanged} unchanged, ${run.held} held, ${run.rejected} rejected`;
