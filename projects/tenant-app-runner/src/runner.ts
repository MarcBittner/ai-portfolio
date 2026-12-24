import { fork, type ChildProcess } from "node:child_process";
import { fileURLToPath } from "node:url";
import type { Limits } from "./limits.js";

export type Outcome = "ok" | "error" | "timeout" | "crashed" | "rate_limited" | "queue_full" | "paused";

const WORKER = fileURLToPath(new URL("./worker.mjs", import.meta.url));
/** heap for the one process every app shares when limits are off */
const SHARED_HEAP_MB = 128;
const CLIENT_TIMEOUT_MS = 2000;

interface Job {
  app: string;
  n: number;
  done: (o: Outcome) => void;
  timer?: NodeJS.Timeout;
}

/** One worker process. With limits: heap cap, run timeout, concurrency, rate limit and a pause after repeated kills. */
export class Sandbox {
  restarts = 0;
  timeStops = 0;
  private child!: ChildProcess;
  private ready!: Promise<void>;
  private running = new Map<number, Job>();
  private waiting: Job[] = [];
  private nextId = 0;
  private tokens: number;
  private refilled = Date.now();
  private kills = 0;
  private pausedUntil = 0;
  private closed = false;
  private up = false;

  constructor(private limits: Limits | null) {
    this.tokens = limits?.rps ?? 0;
    this.start();
  }

  whenReady() {
    return this.ready;
  }

  private start() {
    this.up = false;
    // Empty env: tenant code cannot read the platform's variables.
    const child = fork(WORKER, [], {
      env: {},
      execArgv: [`--max-old-space-size=${this.limits?.memoryMb ?? SHARED_HEAP_MB}`, "--max-semi-space-size=2"],
      stdio: ["ignore", "ignore", "ignore", "ipc"],
    });
    this.child = child;
    this.ready = new Promise((resolve) => {
      child.on("message", (m: { ready?: boolean; id?: number; ok?: boolean }) => {
        if (m.ready) {
          this.up = true;
          resolve();
          this.pump();
          return;
        }
        const job = this.running.get(m.id!);
        if (!job) return;
        this.running.delete(m.id!);
        this.kills = 0;
        this.finish(job, m.ok ? "ok" : "error");
        this.pump();
      });
      child.on("exit", () => {
        resolve();
        if (child !== this.child || this.closed) return;
        this.replace("crashed");
      });
    });
    child.on("error", () => {});
  }

  private replace(outcome: Outcome) {
    const lost = [...this.running.values()];
    this.running.clear();
    for (const job of lost) this.finish(job, outcome);
    this.restarts++;
    if (this.limits && ++this.kills >= 3) {
      this.pausedUntil = Date.now() + 1000;
      this.kills = 0;
      for (const job of this.waiting.splice(0)) this.finish(job, "paused");
    }
    this.start();
  }

  call(app: string, n: number): Promise<Outcome> {
    return new Promise((done) => {
      const l = this.limits;
      if (l) {
        const now = Date.now();
        if (now < this.pausedUntil) return done("paused");
        this.tokens = Math.min(l.rps, this.tokens + ((now - this.refilled) / 1000) * l.rps);
        this.refilled = now;
        if (this.tokens < 1) return done("rate_limited");
        this.tokens -= 1;
        if (this.waiting.length >= l.concurrency * 4) return done("queue_full");
      }
      const job: Job = { app, n, done };
      if (!l) job.timer = setTimeout(() => this.finish(job, "timeout"), CLIENT_TIMEOUT_MS);
      this.waiting.push(job);
      this.pump();
    });
  }

  private pump() {
    if (!this.up || this.closed) return;
    const max = this.limits?.concurrency ?? Infinity;
    while (this.waiting.length && this.running.size < max && this.child.connected) {
      const job = this.waiting.shift()!;
      const id = ++this.nextId;
      this.running.set(id, job);
      if (this.limits) {
        const child = this.child;
        job.timer = setTimeout(() => {
          if (child !== this.child || !this.running.delete(id)) return;
          this.finish(job, "timeout");
          this.child = undefined as unknown as ChildProcess;
          child.kill("SIGKILL");
          this.timeStops++;
          this.replace("crashed");
        }, this.limits.timeoutMs);
      }
      this.child.send({ id, app: job.app, n: job.n }, (err) => void err);
    }
  }

  private finish(job: Job, outcome: Outcome) {
    clearTimeout(job.timer);
    const done = job.done;
    job.done = () => {};
    done(outcome);
  }

  close() {
    this.closed = true;
    for (const job of [...this.running.values(), ...this.waiting]) this.finish(job, "error");
    this.running.clear();
    this.waiting = [];
    this.child.kill("SIGKILL");
  }
}
