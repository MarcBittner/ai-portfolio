import { REPORTS, report } from "./data.js";
import { decide } from "./decide.js";
import type { Gateway } from "./model.js";
import { buildTriage } from "./workflow.js";

type Span = { step: string; status: string; ms: number | null; output: unknown };

const MAX_RUNS = 200;

export function createApp(gateway: Gateway) {
  const workflow = buildTriage(gateway);
  const runs = new Map<string, any>();

  const trace = (steps: Record<string, any>): Span[] =>
    Object.entries(steps)
      .filter(([id]) => id !== "input")
      .map(([step, s]) => ({
        step,
        status: s.status,
        ms: s.endedAt && s.startedAt ? s.endedAt - s.startedAt : null,
        output: s.status === "suspended" ? s.suspendPayload?.draft : s.output,
      }));

  const view = (runId: string, result: any) => ({
    runId,
    status: result.status,
    trace: trace(result.steps),
    ...(result.status === "failed" ? { error: String(result.error?.message ?? result.error) } : {}),
  });

  return {
    board: () =>
      REPORTS.map((r) => ({ id: r.id, title: r.title, from: r.from, text: r.text, ...decide(r) })).sort(
        (a, b) => b.priority - a.priority,
      ),

    async start(reportId: string) {
      if (!report(reportId)) return null;
      const run = await workflow.createRun();
      const result = await run.start({ inputData: { reportId } });
      runs.set(run.runId, run);
      if (runs.size > MAX_RUNS) runs.delete(runs.keys().next().value!);
      return view(run.runId, result);
    },

    async resume(runId: string, approved: boolean, badFix: boolean) {
      const run = runs.get(runId);
      if (!run) return null;
      // A run resumes exactly once.
      runs.delete(runId);
      const result = await run.resume({ step: "human-approval", resumeData: { approved, badFix } });
      return view(runId, result);
    },
  };
}
