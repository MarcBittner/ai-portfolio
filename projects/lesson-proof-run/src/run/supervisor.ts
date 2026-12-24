import { type Subprocess, spawn } from "bun";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { connect, migrate } from "../pipeline/db.ts";
import { resetNight } from "../pipeline/night.ts";

/** Starts the web server and the worker. Starts a new worker when the old one dies; ends when the web server ends. */
const root = process.cwd();
const dev = process.argv.includes("--dev");
const workerFile = join(root, dev ? "src/run/worker.ts" : "dist/worker.js");
const port = process.env.PORT ?? "8080";
const env = { ...process.env, APP_ROOT: root, PORT: port, HOSTNAME: "0.0.0.0", WRITER_URL: process.env.WRITER_URL ?? `http://127.0.0.1:${port}/api/writer` };

const db = connect(process.env.DATABASE_URL, 2);
await migrate(db, root);
await db.query("truncate worker");
await resetNight(db, { start: false });

const server = join(root, ".next/standalone/server.js");
if (!dev && !existsSync(server)) throw new Error("no build found: run bun run build first");
const web = spawn(dev ? ["node", join(root, "node_modules/next/dist/bin/next"), "dev", "-p", port] : ["node", server], { cwd: root, env, stdio: ["ignore", "inherit", "inherit"] });

let stopping = false;
let worker: Subprocess | null = null;
const startWorker = () => {
  const w = spawn(["bun", workerFile], { cwd: root, env, stdio: ["ignore", "inherit", "inherit"] });
  worker = w;
  console.log(`worker ${w.pid} started`);
  void w.exited.then(async () => {
    const how = w.signalCode ?? `exit ${w.exitCode}`;
    console.log(`worker ${w.pid} ended (${how})`);
    await db.query("update worker set ended_at = clock_timestamp(), ended_how = $2 where pid = $1 and ended_at is null", [w.pid, how]).catch(() => {});
    if (stopping) return;
    await Bun.sleep(700);
    startWorker();
  });
};
startWorker();

const stop = () => { stopping = true; worker?.kill("SIGTERM"); web.kill("SIGTERM"); };
process.on("SIGTERM", stop);
process.on("SIGINT", stop);
const code = await web.exited;
stopping = true;
(worker as Subprocess | null)?.kill("SIGTERM");
process.exit(stopping && code === null ? 0 : (code ?? 1));
