import { ChangeStopped, type Case, type Engine, type Stopped, type TestRun, type Trace } from "./types";

export type EngineState = { is: "loading"; percent: number } | { is: "ready" } | { is: "failed"; why: string };

type Message = { loading: number } | { ready: true } | { failed: string }
  | { id: number; result: { stopped?: Stopped } & Record<string, unknown> } | { id: number; crashed: string };

const SECONDS = 10;

/** PHP in a worker of its own, so that a change that never ends can be stopped and PHP started afresh. */
export class BrowserEngine implements Engine {
  private worker!: Worker;
  private ready!: Promise<void>;
  private isReady!: () => void;
  private next = 1;
  private waiting = new Map<number, { done: (r: Record<string, unknown>) => void; failed: (e: Error) => void }>();

  constructor(private readonly tell: (s: EngineState) => void) { this.start(); }

  private start() {
    this.tell({ is: "loading", percent: 0 });
    this.ready = new Promise((done) => { this.isReady = done; });
    this.worker = new Worker("/engine/worker.js");
    this.worker.onerror = () => this.tell({ is: "failed", why: "the PHP worker could not start" });
    this.worker.onmessage = ({ data }: MessageEvent<Message>) => {
      if ("loading" in data) this.tell({ is: "loading", percent: data.loading });
      else if ("ready" in data) { this.tell({ is: "ready" }); this.isReady(); }
      else if ("failed" in data) this.tell({ is: "failed", why: data.failed });
      else {
        const job = this.waiting.get(data.id);
        this.waiting.delete(data.id);
        if ("crashed" in data) {
          job?.failed(new ChangeStopped({ message: data.crashed, file: null, line: null }));
          this.restart();
        } else if (data.result.stopped) job?.failed(new ChangeStopped(data.result.stopped));
        else job?.done(data.result);
      }
    };
  }

  restart() {
    this.worker.terminate();
    for (const { failed } of this.waiting.values()) failed(new ChangeStopped({ message: "PHP was started again.", file: null, line: null }));
    this.waiting.clear();
    this.start();
  }

  private async run(code: string, tests: string, payload: object): Promise<Record<string, unknown>> {
    await this.ready;
    const id = this.next++;
    return new Promise((done, failed) => {
      const clock = setTimeout(() => {
        this.waiting.delete(id);
        failed(new ChangeStopped({ message: `The change did not finish within ${SECONDS} seconds, so it was stopped. PHP is starting again.`, file: null, line: null }));
        this.restart();
      }, SECONDS * 1000);
      const end = <T,>(f: (x: T) => void) => (x: T) => { clearTimeout(clock); f(x); };
      this.waiting.set(id, { done: end(done), failed: end(failed) });
      this.worker.postMessage({ id, job: { code, tests, payload } });
    });
  }

  async runCases(code: string, cases: Case[]) {
    return (await this.run(code, "", { mode: "cases", cases })).traces as Trace[];
  }

  async runTests(code: string, tests: string) {
    return (await this.run(code, tests, { mode: "tests" })) as unknown as TestRun;
  }

  close() { this.worker.terminate(); }
}
