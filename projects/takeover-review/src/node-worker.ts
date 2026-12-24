import { Worker, isMainThread, parentPort } from "node:worker_threads";
import { answer } from "./answer.ts";
import type { Port } from "./supervise.ts";
import type { Job } from "./core/types.ts";

if (!isMainThread) parentPort?.once("message", (job: Job) => void answer(job, (message) => parentPort!.postMessage(message)));

export function openNodeWorker(): Port {
  const worker = new Worker(new URL(import.meta.url), { stderr: true, stdout: true });
  return {
    send: (job) => worker.postMessage(job),
    listen: (message, ended) => {
      worker.on("message", message);
      worker.on("error", (error) => ended(`Postgres stopped working: ${error.message}`));
      worker.on("exit", () => ended("Postgres stopped working and ended its worker."));
    },
    stop: () => void worker.terminate(),
  };
}
