import type { Execution, Input } from "./execute";

const START_MS = 20_000;
export const LIMIT_MS = 4_000;

export type WorkerLike = Pick<Worker, "postMessage" | "terminate"> & { onmessage: ((e: MessageEvent) => void) | null; onerror: ((e: ErrorEvent) => void) | null };
const startWorker = (): WorkerLike => new Worker(new URL("./run.worker.ts", import.meta.url), { type: "module" });

/** Every replay gets its own worker, so an endless loop can be stopped and nothing carries over. */
export function run(input: Input, start: () => WorkerLike = startWorker, limit = LIMIT_MS): Promise<Execution> {
  return new Promise((resolve) => {
    const worker = start();
    let timer: ReturnType<typeof setTimeout>;
    const finish = (result: Execution) => {
      clearTimeout(timer);
      worker.terminate();
      resolve(result);
    };
    timer = setTimeout(() => finish({ failure: "The replay could not start. Reload the page and try again." }), START_MS);
    worker.onerror = (e) => finish({ failure: e.message || "The replay stopped without a reason." });
    worker.onmessage = (e) => {
      if (e.data.ready) {
        clearTimeout(timer);
        timer = setTimeout(() => finish({ failure: `It was still running after ${limit / 1000} seconds and was stopped. Look for a loop that never ends.` }), limit);
        worker.postMessage(input);
      } else finish(e.data.done);
    };
  });
}
