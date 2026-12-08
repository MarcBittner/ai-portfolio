import { Client, Connection } from "@temporalio/client";
import { NativeConnection, Runtime, DefaultLogger, Worker } from "@temporalio/worker";
import { spawn } from "node:child_process";
import path from "node:path";
import * as activities from "./activities";

export const TASK_QUEUE = "collections";

// One container, one process tree: the Temporal dev server keeps history in memory and listens on loopback only.
export async function startTemporal(): Promise<Client> {
  let address = process.env.TEMPORAL_ADDRESS;
  if (!address) {
    address = "127.0.0.1:7233";
    const server = spawn(process.env.TEMPORAL_BIN ?? "temporal", ["server", "start-dev", "--headless", "--ip", "127.0.0.1", "--port", "7233", "--log-level", "error"], {
      stdio: ["ignore", "ignore", "inherit"], env: { ...process.env, HOME: "/tmp" },
    });
    server.on("exit", (code) => { console.error(`temporal server exited (${code})`); process.exit(1); });
  }
  Runtime.install({ logger: new DefaultLogger("ERROR") });
  let native: NativeConnection | undefined;
  for (let i = 0; !native; i++) {
    try {
      native = await NativeConnection.connect({ address });
    } catch (e) {
      if (i > 60) throw e;
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  const worker = await Worker.create({
    connection: native, taskQueue: TASK_QUEUE, activities,
    workflowBundle: { codePath: path.join(__dirname, "workflow-bundle.js") },
    maxCachedWorkflows: 30, maxConcurrentActivityTaskExecutions: 8, maxConcurrentWorkflowTaskExecutions: 8,
  });
  void worker.run().catch((e) => { console.error(e); process.exit(1); });
  return new Client({ connection: await Connection.connect({ address }) });
}
