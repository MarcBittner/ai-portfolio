import { fork } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { WorkerPort } from "../engine/measure.ts";
import type { Reply } from "../engine/types.ts";

const candidates = ["./run-worker.mjs", "../../dist/run-worker.mjs"].map((path) => fileURLToPath(new URL(path, import.meta.url)));

export function nodeWorkers(packagesFrom?: string): () => WorkerPort {
  const file = candidates.find((path) => existsSync(path));
  if (!file) throw new Error("run-worker.mjs is missing next to cli.mjs. Copy both files.");
  return () => {
    const child = fork(file, packagesFrom ? [packagesFrom] : [], { serialization: "advanced", execArgv: [], stdio: ["ignore", "ignore", "ignore", "ipc"] });
    let receive: (reply: Reply | null) => void = () => {};
    child.on("message", (reply) => receive(reply as Reply));
    child.on("error", () => receive(null));
    child.on("exit", () => receive(null));
    return { post: (request) => void child.send(request), listen: (next) => { receive = next; }, stop: () => void child.kill("SIGKILL") };
  };
}
