import { useEffect, useState } from "react";
import type { Answer, Job, RepairNote } from "./worker";
import type { Fix } from "./engine/fixes";
import type { Plan } from "./engine/plan";

/** Starts a fresh worker for each question and stops the one before, so an old answer can never arrive late. */
function run(job: Job, onAnswer: (a: Answer) => void, onFail: () => void) {
  const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  worker.onmessage = (e: MessageEvent<Answer>) => onAnswer(e.data);
  worker.onerror = onFail;
  worker.postMessage(job);
  return () => worker.terminate();
}

export interface PlanState { plan: Plan | null; job: Job | null; repairs: RepairNote[]; busy: boolean; failed: boolean }

export function usePlan(job: Extract<Job, { kind: "plan" }>): PlanState {
  const [s, set] = useState<PlanState>({ plan: null, job: null, repairs: [], busy: true, failed: false });
  useEffect(() => {
    set((p) => ({ ...p, busy: true, failed: false }));
    return run(job, (a) => {
      if (a.kind === "plan") set({ plan: a.plan, job, repairs: [], busy: false, failed: false });
      if (a.kind === "repairs") set((p) => ({ ...p, repairs: a.repairs }));
    }, () => set((p) => ({ ...p, busy: false, failed: true })));
  }, [job]);
  return s;
}

export function useFixes(job: Extract<Job, { kind: "fixes" }>): { fixes: Fix[] | null; failed: boolean } {
  const [s, set] = useState<{ job: Job | null; fixes: Fix[] | null; failed: boolean }>({ job: null, fixes: null, failed: false });
  useEffect(() => run(job, (a) => a.kind === "fixes" && set({ job, fixes: a.fixes, failed: false }), () => set({ job, fixes: null, failed: true })), [job]);
  return s.job === job ? s : { fixes: null, failed: false };
}
