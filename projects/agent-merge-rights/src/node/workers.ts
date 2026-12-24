import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { Worker } from "node:worker_threads";
import type { WorkerPort } from "../engine/measure.ts";
import type { Reply } from "../engine/types.ts";

const candidates = ["./run-worker.js", "../../dist/run-worker.js"].map((path) => fileURLToPath(new URL(path, import.meta.url)));

export function nodeWorkers(packagesFrom?: string): () => WorkerPort {
  const file = candidates.find((path) => existsSync(path));
  if (!file) throw new Error("run-worker.js is missing next to cli.js. Copy both files.");
  return () => {
    const worker = new Worker(file, { workerData: { packagesFrom }, resourceLimits: { maxOldGenerationSizeMb: 256 }, stdout: true, stderr: true });
    let receive: (reply: Reply | null) => void = () => {};
    worker.on("message", (reply: Reply) => receive(reply));
    worker.on("error", () => receive(null));
    return { post: (request) => worker.postMessage(request), listen: (next) => { receive = next; }, stop: () => void worker.terminate() };
  };
}
