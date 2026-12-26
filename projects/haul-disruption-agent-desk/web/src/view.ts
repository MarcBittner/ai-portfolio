import type { Fact, Run, Visit } from "./api";

export const tonnes = (n: number) => `${n.toLocaleString("en-US")} t`;
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** Trucks per unit, in the order of the units given. */
export function parked(at: Record<string, string>, units: string[]): Record<string, string[]> {
  return Object.fromEntries(units.map((u) => [u, Object.keys(at).filter((t) => at[t] === u).sort()]));
}

export const factText = (f: Fact) => `${f.asset} ${f.state}${f.until ? ` until ${f.until}` : ""}`;

export type Stage = "start" | "running" | "stopped" | "failed" | "stale" | "question" | "none" | "ready" | "sent";

/** Where the reader stands. A new log line outranks a plan, because the plan does not know it. */
export function stage(visit: Visit): Stage {
  const run: Run | null = visit.run;
  if (!run) return "start";
  if (run.status !== "done") return run.status;
  if (visit.lines.length > run.lines) return "stale";
  if (run.sent) return "sent";
  if (run.result!.open_lines.length) return "question";
  return run.result!.plan ? "ready" : "none";
}
