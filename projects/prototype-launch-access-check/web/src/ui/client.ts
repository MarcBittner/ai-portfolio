import type { RunInput, RunResult } from "../engine/run";

export interface Problem { where: "prototype" | "repair" | "check"; line: number; message: string; statement: string }
export type Outcome = { result: RunResult; ms: number } | { problem: Problem };

const LIMIT_SECONDS = 45;
let worker: Worker | null = null;
let next = 1;
const waiting = new Map<number, (o: Outcome) => void>();

function stop(message: string) {
  worker?.terminate();
  worker = null;
  const all = [...waiting.values()];
  waiting.clear();
  for (const done of all) done({ problem: { where: "check", line: 0, message, statement: "" } });
}

/** Runs one check in a worker. SQL that never ends is cut off with the worker it runs in, and a newer check does not wait for an older one. */
export function runInWorker(input: RunInput): Promise<Outcome> {
  if (waiting.size) stop("A newer check took its place.");
  if (!worker) {
    worker = new Worker(new URL("../engine/worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (e: MessageEvent<{ id: number } & Outcome>) => {
      waiting.get(e.data.id)?.(e.data);
      waiting.delete(e.data.id);
    };
    worker.onerror = () => stop("PostgreSQL could not start in this browser. Reload the page, or try a current browser.");
  }
  const id = next++;
  return new Promise((resolve) => {
    const timer = setTimeout(() => stop(`The check was stopped after ${LIMIT_SECONDS} seconds. Look for a statement or a rule that never ends.`), LIMIT_SECONDS * 1000);
    waiting.set(id, (o) => { clearTimeout(timer); resolve(o); });
    worker!.postMessage({ id, input });
  });
}
