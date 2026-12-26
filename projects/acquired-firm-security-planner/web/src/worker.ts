import { type Best, type Plan, type Remedy, bestOrder, remedies } from "./engine";

export interface Ask { plan: Plan; order: string[] }
export type Told = { best: Best } | { ways: Remedy[] };

/** Runs the search beside the page, so that the page answers while it works. */
self.onmessage = (e: MessageEvent<Ask>) => {
  const tell = (t: Told) => self.postMessage(t);
  const best = bestOrder(e.data.plan, e.data.order);
  tell({ best });
  tell({ ways: remedies(e.data.plan, best.order) });
};
