import type { Ask, Reply } from "./worker";

/** Seconds after which one calculation is given up. */
const PATIENCE = 90;

/** A few workers that can be thrown away: a changed input makes the running work worthless. */
export class Pool {
  private workers: Worker[] = [];
  private waiting: { ask: Ask; done: (r: never) => void; fail: (e: Error) => void }[] = [];
  private idle: Worker[] = [];
  private timers = new Map<Worker, ReturnType<typeof setTimeout>>();

  constructor(private size: number) {}

  run<K extends Ask["kind"]>(ask: Extract<Ask, { kind: K }>): Promise<Reply[K]> {
    return new Promise((done, fail) => {
      this.waiting.push({ ask, done: done as never, fail });
      this.next();
    });
  }

  private next() {
    if (!this.waiting.length) return;
    let worker = this.idle.pop();
    if (!worker) {
      if (this.workers.length >= this.size) return;
      worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
      this.workers.push(worker);
    }
    const job = this.waiting.shift()!, w = worker;
    const drop = (message: string) => {
      clearTimeout(this.timers.get(w));
      w.terminate();
      this.workers = this.workers.filter((x) => x !== w);
      job.fail(new Error(message));
      this.next();
    };
    this.timers.set(w, setTimeout(() => drop(
      `This case takes too long to simulate: ${PATIENCE} seconds were not enough. Try longer prompts, shorter answers, tighter limits or fewer servers.`), PATIENCE * 1000));
    w.onmessage = (e) => {
      clearTimeout(this.timers.get(w));
      this.idle.push(w);
      if (e.data.error) job.fail(new Error(e.data.error)); else job.done(e.data.reply as never);
      this.next();
    };
    w.onerror = () => drop("The calculation stopped. Reload the page.");
    w.postMessage({ id: 0, ask: job.ask });
  }

  /** Stop everything; promises of dropped work never settle, so check for staleness before use. */
  clear() {
    this.workers.forEach((w) => { clearTimeout(this.timers.get(w)); w.terminate(); });
    this.timers.clear();
    this.workers = [];
    this.idle = [];
    this.waiting = [];
  }
}
