import { Worker } from "node:worker_threads";

export type SandboxResult = { ok: boolean; output: string; killed?: "memory" | "timeout"; ms: number };

const JOB = `
const { parentPort, workerData } = require("node:worker_threads");
if (workerData.hog) { const keep = []; for (;;) keep.push(new Array(10000).fill(keep.length + 0.5)); }
let sum = 0; for (let i = 1; i <= 200000; i++) sum += i % 97;
parentPort.postMessage("processed 200000 rows, checksum " + sum);
`;

// A worker thread with a hard heap limit stands in for the agent's pod: exceeding it kills only the worker.
export function runSandboxed(memoryMb: number, hog: boolean, timeoutMs = 8000): Promise<SandboxResult> {
  const start = performance.now();
  return new Promise((resolve) => {
    let done = false;
    const finish = (r: Omit<SandboxResult, "ms">) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      void worker.terminate();
      resolve({ ...r, ms: Math.round(performance.now() - start) });
    };
    const worker = new Worker(JOB, {
      eval: true,
      env: {},
      workerData: { hog },
      resourceLimits: { maxOldGenerationSizeMb: memoryMb, maxYoungGenerationSizeMb: 8 },
    });
    const timer = setTimeout(() => finish({ ok: false, output: "killed at the time limit", killed: "timeout" }), timeoutMs);
    worker.on("message", (m) => finish({ ok: true, output: String(m) }));
    worker.on("error", (e: NodeJS.ErrnoException) =>
      finish(
        e.code === "ERR_WORKER_OUT_OF_MEMORY"
          ? { ok: false, output: `OOMKilled at the ${memoryMb} MB limit`, killed: "memory" }
          : { ok: false, output: e.message },
      ),
    );
    worker.on("exit", (code) => finish({ ok: false, output: `exited with code ${code}` }));
  });
}
