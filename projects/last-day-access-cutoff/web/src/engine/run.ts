import { closesAt } from "./model";
import { newRun } from "./planner";
import type { Plan, Run, Step, Way } from "./types";

export const RETRY_AFTER = 30;

export function start(plan: Plan): Run {
  const run = newRun(plan);
  return { ...run, trail: plan.prep.map((s) => ({ at: s.finish, wayId: s.wayId, type: "prep", outcome: "done" })) };
}

export function complete(run: Run, step: Step, plan: Plan): Run {
  const { [step.id]: _, ...retryAt } = run.retryAt;
  const next: Run = {
    ...run, now: step.finish, retryAt,
    trail: [...run.trail, { at: step.finish, wayId: step.wayId, type: step.type, outcome: "done" }],
  };
  if (step.type === "cut") next.done = { ...run.done, [step.wayId]: step.finish };
  if (step.type === "handover" || step.handoverFirst) next.handed = [...run.handed, step.wayId];
  if (step.type === "handover") next.late = [...run.late, ...plan.losses.filter((l) => l.wayId === step.wayId)];
  return next;
}

/** A failed try still costs its minutes. The step waits, the others go first. */
export function fail(run: Run, step: Step): Run {
  return {
    ...run, now: step.finish, retryAt: { ...run.retryAt, [step.id]: step.finish + RETRY_AFTER },
    trail: [...run.trail, { at: step.finish, wayId: step.wayId, type: step.type, outcome: "failed" }],
  };
}

export function reopen(run: Run, way: Way, seenAt: number, logEnd: number): Run {
  const { [way.id]: _, ...done } = run.done;
  const now = Math.max(run.now, Math.ceil(logEnd));
  return {
    ...run, now, done, forced: [...new Set([...run.forced, way.id])],
    trail: [...run.trail, { at: seenAt, wayId: way.id, type: "cut", outcome: "reopened" }],
  };
}

const NEXT_MORNING = 1440 - 9 * 60;

/** A made-up log for the sample: a second export key nobody knew about still works until the step is done again. */
export function sampleLog(ways: Way[], run: Run, stamp: (at: number) => string, quote: (s: string) => string): string {
  const rows: { at: number; way: string; event: string; outcome: string }[] = [];
  const add = (at: number, w: Way, event: string, outcome: string) => rows.push({ at, way: w.name, event, outcome });
  const morning = Math.max(NEXT_MORNING, run.now) + 60;
  const surprise = ways.find((w) => w.kind === "token" && !run.forced.includes(w.id));
  const watched = ways.find((w) => w.kind === "app" && w.records > 0 && closesAt(w, ways, run.done, run.forced) > 12 && !(w.id in run.done));
  if (watched) add(12, watched, "opened 2 member files", "ok");
  for (const w of ways) {
    const closed = closesAt(w, ways, run.done, run.forced);
    if (closed === Infinity) continue;
    add(closed, w, w.kind === "identity" ? "sign-in blocked" : "access ended", "removed");
    if (w === surprise) add(550, w, "read 412 rows with a second key", "ok");
    else if (w.kind === "app") add(morning, w, "sign-in", "refused");
  }
  rows.sort((a, b) => a.at - b.at);
  return ["time,way,event,outcome", ...rows.map((r) => [stamp(r.at), r.way, r.event, r.outcome].map(quote).join(","))].join("\n");
}
