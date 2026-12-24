import { createRequire } from "node:module";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { serve } from "../engine/sandbox.ts";
import type { Request } from "../engine/types.ts";

/**
 * Code that fills the memory can end its whole process, not only its thread. So the tests run in a thread of a process
 * of their own. The main thread stays free and ends the process when the command is gone, even during an endless loop.
 */
function keepWorker(packagesFrom: string | undefined): void {
  const worker = new Worker(new URL(import.meta.url), { workerData: { packagesFrom }, resourceLimits: { maxOldGenerationSizeMb: 256 }, stdout: true, stderr: true });
  process.on("message", (request: Request) => worker.postMessage(request));
  process.on("disconnect", () => process.exit());
  worker.on("message", (reply) => process.send!(reply));
  worker.on("error", () => process.exit(1));
}

function runTests(packagesFrom: string | undefined): void {
  const external = createRequire(packagesFrom ?? import.meta.url);
  const answer = serve((reply) => parentPort!.postMessage(reply), external);
  let last = Promise.resolve();
  parentPort!.on("message", (request: Request) => {
    last = last.then(() => answer(request));
  });
}

if (isMainThread) keepWorker(process.argv[2]);
else runTests((workerData as { packagesFrom?: string }).packagesFrom);
