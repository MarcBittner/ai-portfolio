import type { Change, Files, Learned, Listed, Module, Program, Reply, Request, TestId, Tried } from "./types.ts";
import { testKey } from "./types.ts";

export interface WorkerPort {
  post(request: Request): void;
  /** `null` means that the worker died. */
  listen(receive: (reply: Reply | null) => void): void;
  stop(): void;
}

export type Result = "caught" | "timed out" | "got through" | "not reached" | "skipped by a comment";
export type MeasuredChange = Change & { result: Result; by?: string };

export interface Measurement {
  changes: MeasuredChange[];
  tests: { key: string; file: string; ms: number }[];
  /** Tests whose result differed between runs of the unchanged code. */
  unstable: { key: string; file: string; runs: ("passed" | "failed")[]; error: string }[];
  /** Tests that failed every time on the unchanged code, and files with a syntax error. They cannot catch anything. */
  failing: { key: string; file: string; error: string }[];
  skipped: string[];
  lines: Record<string, { total: number; covered: number }>;
  /** One entry (the file) for every change that the Stryker configuration leaves out. */
  ignored?: string[];
  runs: { unchanged: number; done: number; withoutPlan: number };
  seconds: number;
}

export interface Options {
  spawn: () => WorkerPort;
  compile: (files: Files, only?: string[]) => Program | Promise<Program>;
  workers: number;
  /** Time a worker gets on top of twenty times what the unchanged code needed. */
  limitMs: number;
  only?: string[];
  onProgress?: (done: number, total: number) => void;
}

/** A worker that is ended and replaced when it does not answer in time. */
export class Host {
  private port: WorkerPort | null = null;
  private spawn: () => WorkerPort;
  private modules: Module[];
  started = 0;

  constructor(spawn: () => WorkerPort, modules: Module[]) {
    this.spawn = spawn;
    this.modules = modules;
  }

  ask(request: Request, limitMs: number): Promise<Exclude<Reply, { type: "started" }> | null> {
    if (!this.port) {
      this.port = this.spawn();
      this.port.post({ type: "load", modules: this.modules });
    }
    const { port } = this;
    this.started = 0;
    return new Promise((resolve) => {
      // The clock starts with the first test, so that starting a worker is not counted.
      let timer = setTimeout(() => finish(null), limitMs + 10_000);
      const finish = (reply: Exclude<Reply, { type: "started" }> | null) => {
        clearTimeout(timer);
        port.listen(() => {});
        if (reply === null) this.stop();
        resolve(reply);
      };
      port.listen((reply) => {
        if (reply?.type !== "started") return finish(reply);
        if (this.started === 0) {
          clearTimeout(timer);
          timer = setTimeout(() => finish(null), limitMs);
        }
        this.started += 1;
      });
      port.post(request);
    });
  }

  async list(limitMs: number): Promise<Listed> {
    const reply = await this.ask({ type: "list" }, limitMs);
    if (reply?.type !== "listed") throw new Error("The test files could not be read: loading them did not end in time.");
    return reply.value;
  }

  async try(tests: TestId[], on: { file: string; n: number } | null, limitMs: number): Promise<Tried | null> {
    const reply = await this.ask({ type: "try", tests, on }, limitMs);
    return reply?.type === "tried" ? reply.value : null;
  }

  async learn(test: TestId, clockShiftMs: number, limitMs: number): Promise<Learned> {
    const reply = await this.ask({ type: "learn", test, clockShiftMs }, limitMs);
    return reply?.type === "learned" ? reply.value : { error: "The test ran out of time or memory", ms: limitMs, reached: [], lines: {} };
  }

  stop(): void {
    this.port?.stop();
    this.port = null;
  }
}

/**
 * The unchanged code runs three times, each time with the clock a third of a minute and a third of a day further on
 * (and some days), so a test that depends on the time shows itself now and not at midnight.
 */
const HOUR = 3_600_000;
export const CLOCK_SHIFTS = [0, 32 * HOUR + 20_000, 88 * HOUR + 40_000];

export async function measure(files: Files, options: Options): Promise<Measurement> {
  const start = performance.now();
  const program = await options.compile(files, options.only);
  const hosts = Array.from({ length: Math.max(1, options.workers) }, () => new Host(options.spawn, program.modules));
  const spread = async <T>(items: T[], work: (host: Host, item: T) => Promise<void>) => {
    const queue = [...items];
    await Promise.all(hosts.map(async (host) => {
      for (let item = queue.shift(); item !== undefined; item = queue.shift()) await work(host, item);
    }));
  };

  try {
    const listed = await hosts[0]!.list(options.limitMs * 5);
    const failing: Measurement["failing"] = [...program.broken, ...listed.broken].map(({ file, error }) => ({ key: file, file, error }));
    const unstable: Measurement["unstable"] = [];
    const good: { test: TestId; ms: number; reached: Set<string> }[] = [];
    const seen = new Map<string, Set<number>>();
    await spread(listed.tests, async (host, test) => {
      const runs: Learned[] = [];
      for (const shift of CLOCK_SHIFTS) runs.push(await host.learn(test, shift, options.limitMs * 5));
      const failed = runs.filter((run) => run.error !== null);
      const about = { key: testKey(test), file: test.file, error: failed[0]?.error ?? "" };
      for (const [file, lines] of Object.entries(runs[0]!.lines)) {
        const known = seen.get(file) ?? new Set();
        for (const line of lines) known.add(line);
        seen.set(file, known);
      }
      if (failed.length === runs.length) failing.push(about);
      else if (failed.length > 0) unstable.push({ ...about, runs: runs.map((run) => (run.error === null ? "passed" : "failed")) });
      else good.push({ test, ms: runs[0]!.ms, reached: new Set(runs[0]!.reached) });
    });
    good.sort((a, b) => a.ms - b.ms);

    let done = 0;
    let finished = 0;
    const results = new Map<Change, Pick<MeasuredChange, "result" | "by">>();
    await spread(program.changes, async (host, change) => {
      const able = good.filter((test) => test.reached.has(`${change.file}:${change.n}`));
      if (able.length === 0) results.set(change, { result: "not reached" });
      else {
        const usual = able.reduce((sum, test) => sum + test.ms, 0);
        const tried = await host.try(able.map(({ test }) => test), change, options.limitMs + 20 * usual);
        done += host.started;
        const last = tried?.results.at(-1);
        if (!tried) results.set(change, { result: "timed out" });
        else if (last?.error != null) results.set(change, { result: "caught", by: testKey(last.test) });
        else results.set(change, { result: "got through" });
      }
      options.onProgress?.(++finished, program.changes.length);
    });

    return {
      changes: program.changes.map((change) => ({ ...change, ...results.get(change)! })),
      tests: good.map(({ test, ms }) => ({ key: testKey(test), file: test.file, ms })),
      unstable, failing, skipped: listed.skipped.map(testKey),
      lines: Object.fromEntries(Object.entries(program.lines).map(([file, lines]) => [file, { total: lines.length, covered: lines.filter((line) => seen.get(file)?.has(line)).length }])),
      runs: { unchanged: listed.tests.length * CLOCK_SHIFTS.length, done, withoutPlan: program.changes.length * good.length },
      seconds: (performance.now() - start) / 1000,
    };
  } finally {
    for (const host of hosts) host.stop();
  }
}

export interface OneRun {
  passed: string[];
  failed: { key: string; error: string }[];
  /** The tests did not end and the worker was stopped. */
  stopped: boolean;
  ms: number;
}

/** Runs tests once, with one change switched on or with none. */
export async function runTests(files: Files, options: Omit<Options, "workers" | "only" | "onProgress">, changeKey: string | null, testFile?: string): Promise<OneRun> {
  const program = await options.compile(files);
  const change = changeKey === null ? null : program.changes.find((one) => one.key === changeKey);
  if (change === undefined) throw new Error("This wrong change is no longer in the code.");
  const host = new Host(options.spawn, program.modules);
  try {
    const { tests, broken } = await host.list(options.limitMs * 5);
    const failed = broken.filter(({ file }) => !testFile || file === testFile).map(({ file, error }) => ({ key: file, error }));
    const start = performance.now();
    const tried = await host.try(tests.filter(({ file }) => !testFile || file === testFile), change, options.limitMs * 5);
    const results = tried?.results ?? [];
    failed.push(...results.flatMap(({ test, error }) => (error === null ? [] : [{ key: testKey(test), error }])));
    return { passed: results.filter((one) => one.error === null).map((one) => testKey(one.test)), failed, stopped: tried === null, ms: performance.now() - start };
  } finally {
    host.stop();
  }
}
