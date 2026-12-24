import { setTimeout as sleep } from "node:timers/promises";
import { Calculator, CalculatorGone, CalculatorRefused } from "./calculator.js";
import type { Description, Reply } from "./exchange.js";
import { toSide } from "./importers/index.js";
import { ALL_RULES, type Entry, type Rules } from "./importers/types.js";
import { summarize, type Summary } from "./report.js";
import type { Raw, RunOptions, Store } from "./store.js";

export const AT_ONCE = 3;
const BATCH = 8;
const LEASE_MS = 2_000;
const GIVE_UP_AFTER = 4;

export interface RunEvent { at_ms: number; what: "started" | "stopped" | "took over" | "finished" | "failed"; process: number; done: number }
export interface Measured {
  people: number; median_ms: number; p95_ms: number; people_per_second: number; pause_ms: number; stops: number; lost_to_stops_ms: number;
}
export interface Report { summary: Summary | null; measured: Measured | null; events: RunEvent[]; error: string | null }
export interface LiveRun {
  id: string; store: Store; options: RunOptions; shared: boolean; state: "waiting" | "running"; total: number; done: number;
  events: RunEvent[]; calculator: Calculator | null; pause_ms: number;
}

/** The job for one person, from the stored raw records and nothing else. */
export function jobFor(person: string, raw: { current: Raw; next: Raw }, o: RunOptions, detail: boolean, rules: Rules = o.rules) {
  const [current, next] = [raw.current.body, raw.next.body];
  const left = toSide(JSON.parse(current) as Entry, current, ALL_RULES, o.left);
  const right = o.kind === "definitions" ? { ...left, definition: o.right } : toSide(JSON.parse(next) as Entry, next, rules, o.right);
  return { op: "compare", person, mode: o.kind, fetched_on: o.fetched_on, left, right, lender_rule: o.lender_rule, detail };
}

export class Runner {
  private waiting: LiveRun[] = [];
  private active = new Map<string, LiveRun>();
  private ended = new Map<string, Promise<void>>();
  constructor(private causes: () => Description["causes"], private results: (id: string) => Promise<Awaited<ReturnType<Store["results"]>> | null>) {}

  get inLine(): number { return this.waiting.length; }
  live(id: string): LiveRun | undefined { return this.active.get(id) ?? this.waiting.find((r) => r.id === id); }
  place(id: string): number { return this.waiting.findIndex((r) => r.id === id) + 1; }

  start(run: Pick<LiveRun, "id" | "store" | "options" | "shared" | "total" | "done" | "pause_ms">): Promise<void> {
    const live: LiveRun = { ...run, state: "waiting", events: [], calculator: null };
    this.waiting.push(live);
    let finished!: () => void;
    const end = new Promise<void>((r) => (finished = r));
    this.ended.set(run.id, end);
    void end.then(() => this.ended.delete(run.id));
    this.finishers.set(run.id, finished);
    this.next();
    return end;
  }
  private finishers = new Map<string, () => void>();
  whenDone(id: string): Promise<void> { return this.ended.get(id) ?? Promise.resolve(); }

  private next(): void {
    while (this.active.size < AT_ONCE && this.waiting.length) {
      const run = this.waiting.shift()!;
      run.state = "running";
      this.active.set(run.id, run);
      void this.work(run).finally(() => {
        this.active.delete(run.id);
        this.finishers.get(run.id)?.();
        this.finishers.delete(run.id);
        this.next();
      });
    }
  }

  /** Kills the process of one run. What it had not saved goes back to the queue when its lease runs out. */
  stop(id: string): number | null {
    const run = this.active.get(id);
    if (!run?.calculator || run.calculator.gone) return null;
    const { pid } = run.calculator;
    run.calculator.kill();
    return pid;
  }

  private async work(run: LiveRun): Promise<void> {
    const begun = performance.now();
    const times: number[] = [];
    let [failures, lost, stoppedAt]: [number, number, number | null] = [0, 0, null];
    const note = (what: RunEvent["what"]) => run.events.push({ at_ms: Math.round(performance.now() - begun), what, process: run.calculator?.pid ?? 0, done: run.done });
    const end = async (state: "done" | "failed", error: string | null) => {
      note(state === "done" ? "finished" : "failed");
      run.calculator?.close();
      let summary: Summary | null = null;
      if (state === "done") {
        const { previous } = run.options;
        summary = summarize(await run.store.results(run.id), run.options, this.causes(), previous ? await this.results(previous) : null);
      }
      const report: Report = { summary, measured: measure(times, run, lost), events: run.events, error };
      await run.store.finish(run.id, state, report);
    };

    try {
      while (failures < GIVE_UP_AFTER) {
        const calculator = (run.calculator = new Calculator());
        const by = `process ${calculator.pid}`;
        note(run.events.length ? "took over" : "started");
        try {
          for (;;) {
            const claimed = await run.store.claim(run.id, by, BATCH, LEASE_MS);
            if (!claimed.length) {
              if ((await run.store.open(run.id)) === 0) return await end("done", null);
              await sleep(50);
              if (calculator.gone) throw new CalculatorGone();
              continue;
            }
            for (const person of claimed) {
              const started = performance.now();
              const milliseconds = await this.person(run, calculator, person, by);
              if (milliseconds === null) continue;
              times.push(milliseconds);
              run.done++;
              failures = 0;
              if (stoppedAt !== null) { lost += started + milliseconds - stoppedAt; stoppedAt = null; }
              if (run.pause_ms) await sleep(run.pause_ms);
            }
          }
        } catch (e) {
          if (!(e instanceof CalculatorGone)) { calculator.kill(); throw e; }
          failures++;
          stoppedAt ??= performance.now();
          note("stopped");
        }
      }
      await end("failed", "The calculator stopped several times without finishing one person");
    } catch (e) {
      const message = e instanceof CalculatorRefused ? `The calculator refused a job: ${e.message}` : "The run could not be finished";
      await end("failed", message).catch(() => undefined);
    }
  }

  /** Reads, imports, calculates and saves one person. Null when someone else had saved it already. */
  private async person(run: LiveRun, calculator: Calculator, person: string, by: string): Promise<number | null> {
    const started = performance.now();
    const raw = await run.store.raw(person);
    if (!raw) throw new Error("raw record is gone");
    const reply = await calculator.ask(jobFor(person, raw, run.options, false)) as Required<Pick<Reply, "result" | "result_hash">>;
    let fixed: boolean | null = null;
    const changes = (r: typeof reply) => r.result.changed === "answer" || r.result.changed === "reason";
    if (run.options.kind === "suppliers" && Object.values(run.options.rules).includes(false) && changes(reply))
      fixed = !changes(await calculator.ask(jobFor(person, raw, run.options, false, ALL_RULES)) as typeof reply);
    const milliseconds = performance.now() - started;
    const saved = await run.store.save(run.id, { person, result: reply.result, result_hash: reply.result_hash, fixed_by_rules: fixed, milliseconds, calculated_by: by });
    return saved ? milliseconds : null;
  }
}

function measure(times: number[], run: LiveRun, lost: number): Measured | null {
  if (!times.length) return null;
  const sorted = times.toSorted((a, b) => a - b);
  const at = (q: number) => Math.round(sorted[Math.min(sorted.length - 1, Math.ceil(q * sorted.length) - 1)]! * 10) / 10;
  return {
    people: times.length, median_ms: at(0.5), p95_ms: at(0.95), pause_ms: run.pause_ms,
    people_per_second: Math.round((1000 * times.length) / times.reduce((a, b) => a + b, 0)),
    stops: run.events.filter((e) => e.what === "stopped").length, lost_to_stops_ms: Math.round(lost),
  };
}
