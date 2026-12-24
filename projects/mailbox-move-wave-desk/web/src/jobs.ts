import type { Estate } from "./core/estate";
import type { nightOptions } from "./core/night";
import type { Solution } from "./core/planner";
import type { Config, Waves } from "./core/rules";

export type Job =
  | { type: "plan"; estate: Estate; cfg: Config; start?: Waves }
  | { type: "night"; estate: Estate; cfg: Config; waves: Waves; failed: string[] }
  | { type: "sizes"; estate: Estate; cfg: Config; waves: Waves; regrouped: boolean };
export interface SizeRow {
  later: number;
  weekends: number;
  people: number;
  cost: number;
  waves: Waves | null;
}
export type Answer =
  | { type: "plan"; solution: Solution }
  | { type: "night"; result: ReturnType<typeof nightOptions> }
  | { type: "size"; row: SizeRow; last: boolean };

let current: Worker | null = null;

/** One job at a time: a new one replaces whatever is still being worked out. */
export function run(job: Job, onAnswer: (a: Answer) => void, onFail: () => void) {
  current?.terminate();
  const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  current = worker;
  worker.onmessage = (e: MessageEvent<Answer>) => current === worker && onAnswer(e.data);
  worker.onerror = () => current === worker && onFail();
  worker.postMessage(job);
}
export function cancel() {
  current?.terminate();
  current = null;
}
