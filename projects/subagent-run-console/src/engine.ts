import { Ledger, TOOLS, checkCall } from "./tools";
import { AgentName, Event } from "./types";

export class WorkerCrash extends Error {}
export class Blocked extends Error {}
export class Nondeterminism extends Error {}

const HOUR = 3_600_000;

/**
 * A small durable-execution engine in the shape of a workflow engine: every step with an outcome is
 * written to an append-only history under a stable key. Running the same workflow over that history
 * returns recorded results instead of doing the work again.
 */
export class Run {
  clock = 0;
  replayed = 0;
  private done = new Map<string, Event>();

  constructor(
    readonly runId: string,
    readonly ledger: Ledger,
    readonly history: Event[] = [],
    readonly mode: "live" | "replay" = "live",
  ) {
    for (const e of history) {
      if (e.key) this.done.set(e.key, e);
      this.clock = mode === "live" ? Math.max(this.clock, e.at) : 0;
    }
  }

  log(e: Omit<Event, "seq" | "at">, tookMs = 0): void {
    if (this.mode === "replay") return;
    this.clock += tookMs;
    this.history.push({ seq: this.history.length + 1, at: this.clock, ...e });
  }

  recorded(key: string): Event | undefined {
    return this.done.get(key);
  }

  async step<T>(key: string, event: Omit<Event, "seq" | "at" | "key" | "result">, tookMs: number, work: () => Promise<T> | T): Promise<T> {
    const prior = this.done.get(key);
    if (prior) {
      this.replayed++;
      return prior.result as T;
    }
    if (this.mode === "replay") throw new Nondeterminism(`replay reached "${key}", which is not in the history`);
    const result = await work();
    this.log({ ...event, key, result }, tookMs);
    this.done.set(key, this.history[this.history.length - 1]);
    return result;
  }

  /** The execution engine: a proposed call becomes a real one only after the check, once per key. */
  async tool<T>(agent: AgentName, name: string, args: Record<string, unknown>, opts: { timeoutFirst?: boolean; crashAfterEffect?: boolean } = {}): Promise<T> {
    const key = `${agent}/${name}`;
    if (this.done.has(key)) return this.step<T>(key, { agent, kind: "tool", text: "" }, 0, () => undefined as T);
    const refusal = checkCall(agent, name, args);
    if (refusal) {
      await this.step(`${key}/blocked`, { agent, kind: "blocked", text: `Refused: ${refusal}` }, 5, () => refusal);
      throw new Blocked(refusal);
    }
    if (opts.timeoutFirst && this.mode === "live") {
      for (const [attempt, backoff] of [[1, 500], [2, 1000]] as const) {
        this.log({ agent, kind: "retry", text: `${name} timed out (attempt ${attempt}); retrying in ${backoff} ms` }, 2000 + backoff);
      }
    }
    return this.step<T>(key, { agent, kind: "tool", text: `${name}(${JSON.stringify(args)})` }, 180, () => {
      const idem = `${this.runId}:${key}`;
      const already = this.ledger.applied.get(idem);
      if (already !== undefined) {
        this.log({ agent, kind: "resume", text: `${name}: provider already has idempotency key ${idem}; not sent twice` });
        return already as T;
      }
      const out = TOOLS[name].run(args, this.ledger) as T;
      if (TOOLS[name].sideEffect) this.ledger.applied.set(idem, out);
      if (opts.crashAfterEffect) {
        this.log({ agent, kind: "crash", text: `Worker died after ${name} ran, before the result was saved` });
        throw new WorkerCrash(name);
      }
      return out;
    });
  }

  async waitHours(key: string, hours: number, why: string): Promise<void> {
    await this.step(key, { agent: "coordinator", kind: "timer", text: `Durable timer: ${why}. Nothing stays in memory for ${hours} h` }, hours * HOUR, () => true);
  }
}
