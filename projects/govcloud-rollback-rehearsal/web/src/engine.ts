import type { Report } from "./core/rehearse.ts";
import type { checkProposal, Proposal } from "./core/rewrite.ts";
import type { Bundle, FileKey } from "./core/types.ts";
import type { Job } from "./worker.ts";

export interface Problem {
  message: string;
  file?: FileKey;
  line?: number;
}

const START_LIMIT = 120_000;
const WORK_LIMIT = 30_000;

/** PostgreSQL runs in a worker, so a statement that never ends can be stopped without freezing the page. */
class Engine {
  private worker: Worker | null = null;
  private ready: Promise<void> | null = null;
  private next = 0;
  private waiting = new Map<number, { resolve: (v: any) => void; reject: (p: Problem) => void }>();

  private start(): Promise<void> {
    if (this.ready) return this.ready;
    const worker = (this.worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" }));
    this.ready = new Promise<void>((resolve, reject) => {
      const fail = (why: string) => {
        this.stop();
        reject({ message: `PostgreSQL could not start in this browser. ${why}` } satisfies Problem);
      };
      const timer = setTimeout(() => fail("The download took too long. Try again on a faster connection."), START_LIMIT);
      worker.onerror = (e) => fail(e.message ?? "");
      worker.onmessage = ({ data }) => {
        if (data.ready || data.dead) {
          clearTimeout(timer);
          if (data.ready) resolve();
          else fail(data.dead);
          return;
        }
        const w = this.waiting.get(data.id);
        this.waiting.delete(data.id);
        if (data.error) w?.reject(data.error);
        else w?.resolve(data.value);
      };
    });
    return this.ready;
  }

  /** Ends work nobody waits for any more, so that a statement without an end cannot hold up the next rehearsal. */
  cancel(): void {
    if (this.waiting.size) this.stop();
  }

  private stop(): void {
    this.worker?.terminate();
    this.worker = null;
    this.ready = null;
    for (const w of this.waiting.values()) w.reject({ message: `PostgreSQL was stopped after ${WORK_LIMIT / 1000} seconds. Look for a statement that never ends.` });
    this.waiting.clear();
  }

  private async run<T>(job: Job): Promise<T> {
    await this.start();
    const id = ++this.next;
    return new Promise<T>((resolve, reject) => {
      const timer = setTimeout(() => this.stop(), WORK_LIMIT);
      const end = <A>(f: (a: A) => void) => (a: A) => {
        clearTimeout(timer);
        f(a);
      };
      this.waiting.set(id, { resolve: end(resolve), reject: end(reject) });
      this.worker!.postMessage({ id, job });
    });
  }

  rehearse = (bundle: Bundle) => this.run<Report>({ do: "rehearse", bundle });
  rules = (bundle: Bundle) => this.run<Proposal | { refused: string }>({ do: "rules", bundle });
  check = (bundle: Bundle, proposal: Proposal, names: [string, string]) =>
    this.run<Awaited<ReturnType<typeof checkProposal>>>({ do: "check", bundle, proposal, names });
}

export const engine = new Engine();
