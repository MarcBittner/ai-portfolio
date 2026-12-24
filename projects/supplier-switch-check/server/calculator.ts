import { spawn, type ChildProcess } from "node:child_process";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { check, type Reply } from "./exchange.js";
import { ROOT } from "./paths.js";

/** The process ended while work was waiting for it. The work is not lost: it is still an open item in the queue. */
export class CalculatorGone extends Error {}
export class CalculatorRefused extends Error {}

const ANSWER_WITHIN_MS = 60_000;

/** One Python process that takes a job per line and answers a line per job. */
export class Calculator {
  private waiting = new Map<number, { resolve: (r: Reply) => void; reject: (e: Error) => void; timer: NodeJS.Timeout }>();
  private next = 1;
  private child: ChildProcess;
  gone = false;

  constructor() {
    this.child = spawn(process.env.PYTHON ?? "python3", ["-m", "switchcheck.worker"], {
      cwd: ROOT, stdio: ["pipe", "pipe", "ignore"], env: { PATH: process.env.PATH, PYTHONPATH: join(ROOT, "src"), PYTHONUNBUFFERED: "1" },
    });
    this.child.on("error", () => this.end());
    this.child.on("exit", () => this.end());
    this.child.stdin!.on("error", () => this.end());
    createInterface({ input: this.child.stdout! }).on("line", (line) => this.take(line));
  }

  get pid(): number { return this.child.pid ?? 0; }

  ask(job: Record<string, unknown>): Promise<Reply> {
    if (this.gone) return Promise.reject(new CalculatorGone());
    const id = this.next++;
    const line = JSON.stringify(check("job", { ...job, id }));
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => this.kill(), ANSWER_WITHIN_MS);
      this.waiting.set(id, { resolve, reject, timer });
      this.child.stdin!.write(`${line}\n`);
    });
  }

  kill(): void { this.child.kill("SIGKILL"); }
  close(): void { this.child.stdin!.end(); }

  private take(line: string): void {
    let reply: Reply;
    try { reply = check<Reply>("reply", JSON.parse(line)); } catch { return this.kill(); }
    const w = this.waiting.get(reply.id);
    if (!w) return;
    this.waiting.delete(reply.id);
    clearTimeout(w.timer);
    if (reply.ok) w.resolve(reply); else w.reject(new CalculatorRefused(reply.error));
  }

  private end(): void {
    this.gone = true;
    for (const w of this.waiting.values()) { clearTimeout(w.timer); w.reject(new CalculatorGone()); }
    this.waiting.clear();
  }
}

/** One calculator kept open for single questions: opening a person and rebuilding a result. */
export class Desk {
  private calculator: Calculator | null = null;
  async ask(job: Record<string, unknown>): Promise<Reply> {
    if (!this.calculator || this.calculator.gone) this.calculator = new Calculator();
    return this.calculator.ask(job);
  }
  close(): void { this.calculator?.close(); }
}
