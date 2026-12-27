import { compare, decide, drill, takeApart, type Answer, type Breakdown, type Drill, type Fleet, type Verdict } from "./plan";
import { draw, type Request, type Workload } from "./traffic";

export type Ask =
  | { kind: "answer"; fleet: Fleet; traces: Request[][]; margin: number }
  | { kind: "cell"; fleet: Fleet; workload: Workload }
  | { kind: "drill"; fleet: Fleet; trace: Request[]; best: Answer; down: number; load: number };

export interface Full {
  verdict: Verdict;
  rate: number;
  together: Breakdown;
  split: Breakdown;
}
export type Reply = { answer: Full; cell: Answer; drill: { rate: number; rows: Drill[] } };

function work(ask: Ask): Reply[Ask["kind"]] {
  if (ask.kind === "cell") return compare(ask.fleet, draw(ask.workload, 200));
  const { fleet } = ask;
  if (ask.kind === "drill") {
    const { together, split } = ask.best;
    const rate = ask.load * Math.min(together.rate || split.rate, split.rate || together.rate);
    const run = (name: string, c: Answer["split"], role: "prefill" | "decode", copy = false) =>
      drill(fleet, c.layout, ask.trace, rate, name, role, ask.down, copy);
    const rows = [];
    if (together.rate) rows.push(run("Together: one server dies", together, "prefill"));
    if (split.rate) {
      rows.push(run("Split: a prefill server dies", split, "prefill"));
      rows.push(run("Split: a decode server dies, KV freed once sent", split, "decode"));
      rows.push(run("Split: a decode server dies, KV kept until the answer ends", split, "decode", true));
    }
    return { rate, rows };
  }
  const answers = ask.traces.map((t) => compare(fleet, t));
  const verdict = decide(answers, ask.margin);
  const { together, split } = verdict.best;
  const rate = Math.max(together.rate, split.rate) || 0.1;
  const trace = ask.traces[answers.indexOf(verdict.best)];
  return { verdict, rate, together: takeApart(fleet, together.layout, trace, rate), split: takeApart(fleet, split.layout, trace, rate) };
}

self.onmessage = (e: MessageEvent<{ id: number; ask: Ask }>) => {
  const { id, ask } = e.data;
  try {
    self.postMessage({ id, reply: work(ask) });
  } catch (err) {
    self.postMessage({ id, error: err instanceof Error ? err.message : String(err) });
  }
};
