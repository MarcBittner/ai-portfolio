import { createRequire } from "node:module";
import { parentPort, workerData } from "node:worker_threads";
import { serve } from "../engine/sandbox.ts";
import type { Request } from "../engine/types.ts";

const { packagesFrom } = workerData as { packagesFrom?: string };
const external = packagesFrom ? createRequire(packagesFrom) : createRequire(import.meta.url);
const answer = serve((reply) => parentPort!.postMessage(reply), external);
let last = Promise.resolve();
parentPort!.on("message", (request: Request) => {
  last = last.then(() => answer(request));
});
