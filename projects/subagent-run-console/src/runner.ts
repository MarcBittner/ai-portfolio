import { Plan, workflow } from "./agents";
import { Run, WorkerCrash } from "./engine";
import { Ledger, newLedger } from "./tools";
import { Event, Outcome } from "./types";

export interface Result {
  runId: string;
  history: Event[];
  outcome: Outcome;
  ledger: Ledger;
  crashes: number;
  costUsd: number;
  durationMs: number;
}

export async function execute(runId: string, plan: Plan): Promise<Result> {
  const ledger = newLedger();
  const history: Event[] = [];
  let crashes = 0;
  for (;;) {
    const run = new Run(runId, ledger, history);
    if (crashes) run.log({ agent: "coordinator", kind: "resume", text: `New worker picked up the run with ${history.length} events of history` }, 1500);
    try {
      const outcome = await workflow(run, plan);
      run.log({ agent: "coordinator", kind: "done", text: outcome.handedToPerson ? "Handed to a person" : "Customer answered and visit booked" }, 10);
      const costUsd = history.reduce((s, e) => s + (e.costUsd ?? 0), 0);
      return { runId, history, outcome, ledger, crashes, costUsd, durationMs: run.clock };
    } catch (e) {
      if (!(e instanceof WorkerCrash) || ++crashes > 2) throw e;
    }
  }
}

/** Re-runs the workflow over the saved history with an empty ledger: it must decide the same and touch nothing. */
export async function replay(saved: Result, plan: Plan) {
  const ledger = newLedger();
  const run = new Run(saved.runId, ledger, [...saved.history], "replay");
  try {
    const outcome = await workflow(run, { ...plan, ask: undefined });
    return {
      ok: JSON.stringify(outcome) === JSON.stringify(saved.outcome) && ledger.applied.size === 0,
      stepsFromHistory: run.replayed,
      sideEffects: ledger.applied.size,
      outcome,
      error: null as string | null,
    };
  } catch (e) {
    return { ok: false, stepsFromHistory: run.replayed, sideEffects: ledger.applied.size, outcome: null, error: (e as Error).message };
  }
}
