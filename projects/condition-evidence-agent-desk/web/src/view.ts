import type { Run } from "./types";

export function summary(run: Run): string {
  const refused = run.steps.filter((s) => !s.ok).length;
  const n = run.proposals.length;
  return `${n} ${n === 1 ? "suggestion" : "suggestions"} for review. ${run.steps.length} tool calls, ${refused} refused, ${run.ended}.`;
}

export const argsText = (args: Record<string, unknown>): string =>
  Object.entries(args).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`).join("; ");
