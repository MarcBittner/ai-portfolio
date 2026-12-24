import { changePay, findFixes, repair, type Fix } from "./engine/fixes";
import { makePlan, type Ask, type Extra, type Plan } from "./engine/plan";
import type { Standards, Store } from "./engine/types";

export type Job =
  | { kind: "plan"; stores: Store[]; std: Standards; ask: Ask; extras: Record<string, Extra> }
  | { kind: "fixes"; store: Store; std: Standards; daysAhead: number };

export interface RepairNote { store: string; fits: boolean; steps: string[]; hours: number; readers: number; pay: number; result: Store }
export type Answer = { kind: "plan"; plan: Plan } | { kind: "repairs"; repairs: RepairNote[]; done: boolean } | { kind: "fixes"; fixes: Fix[] };

const send = (a: Answer) => postMessage(a);

onmessage = ({ data: job }: MessageEvent<Job>) => {
  if (job.kind === "fixes") return send({ kind: "fixes", fixes: findFixes(job.store, job.std, job.daysAhead) });
  const plan = makePlan(job.stores, job.std, job.ask, job.extras);
  send({ kind: "plan", plan });
  const broken = plan.stores.filter((r) => r.verdict === "fix");
  const repairs: RepairNote[] = [];
  for (const { store } of broken) {
    const r = repair(store, job.std, job.ask.daysAhead);
    repairs.push({
      store: store.name, fits: r.fits, steps: r.steps.map((s) => s.text), hours: r.steps.reduce((h, s) => h + s.hours, 0),
      readers: r.store.readers - store.readers, pay: r.steps.reduce((p, s) => p + changePay(s), 0), result: r.store,
    });
    send({ kind: "repairs", repairs: [...repairs], done: repairs.length === broken.length });
  }
};
