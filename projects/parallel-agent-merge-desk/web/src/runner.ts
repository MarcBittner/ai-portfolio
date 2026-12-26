import { nameOf } from "./words.ts";
import type { Reply, Survey, Verdict, Workspace } from "./types.ts";
import type { Job } from "./worker.ts";

const PATIENCE_MS = 8000;
export interface Progress { done: number; all: number; mask: number }

/** Each job gets a worker of its own, so code that never ends can be stopped from outside. */
function start<T>(job: Job, stop: AbortSignal | undefined, onProgress?: (p: Progress) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    let at = "", timer = 0;
    const end = () => { clearTimeout(timer); worker.terminate(); };
    const wait = () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => {
        end();
        reject(new Error(`A check did not finish in ${PATIENCE_MS / 1000} seconds${at}. Look for a loop that never ends, then run again.`));
      }, PATIENCE_MS);
    };
    stop?.addEventListener("abort", () => { end(); reject(new DOMException("stopped", "AbortError")); });
    worker.onmessage = (e) => {
      if (e.data?.progress) {
        const p = e.data.progress as Progress;
        at = p.mask ? ` with ${nameOf(job.ws, p.mask)}` : "";
        onProgress?.(p);
        wait();
      } else if (e.data && "result" in e.data) { end(); resolve(e.data.result); }
      else if (e.data?.error) { end(); reject(new Error(e.data.error)); }
    };
    worker.onerror = () => { end(); reject(new Error("The checks could not be started in this browser.")); };
    wait();
    worker.postMessage(job);
  });
}

export const runSurvey = (ws: Workspace, stop?: AbortSignal, onProgress?: (p: Progress) => void) => start<Survey>({ kind: "survey", ws }, stop, onProgress);
export const runReply = (ws: Workspace, id: string, reply: Reply, going: number, named: number[]) => start<Verdict>({ kind: "reply", ws, id, reply, going, named }, undefined);
