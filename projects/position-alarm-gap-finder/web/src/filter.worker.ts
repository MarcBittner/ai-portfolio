import type { Reply, Request } from "./model";

interface Exports {
  memory: WebAssembly.Memory;
  _initialize?: () => void;
  buffer(): number;
  max_rows(): number;
  run_batch(runs: number, firstSeed: number, stopAtFirst: number): void;
  run_one(seed: number): number;
  judge_log(rows: number, limit: number, time: number): void;
  rate_could_be(failures: number, runs: number): number;
}

async function open(): Promise<Exports> {
  const reply = await fetch("/filter.wasm").catch(() => null);
  if (!reply?.ok) throw new Error("its file did not arrive");
  const module = await WebAssembly.compile(await reply.arrayBuffer());
  // The filter reads no files and no clock. Whatever its C library imports is answered with "not available".
  const imports: Record<string, Record<string, () => number>> = {};
  for (const i of WebAssembly.Module.imports(module)) (imports[i.module] ??= {})[i.name] = () => 52;
  const filter = (await WebAssembly.instantiate(module, imports)).exports as unknown as Exports;
  filter._initialize?.();
  return filter;
}
const ready = open();
ready.catch(() => {});

function answer(f: Exports, r: Request): Reply {
  const io = () => new Float64Array(f.memory.buffer, f.buffer(), f.max_rows() * 4);
  if (r.kind === "log") {
    io().set(r.rows);
    f.judge_log(r.rows.length / 4, r.limit, r.time);
    const [missed, alarmAt, worst] = io();
    return { missed: !!missed, alarmAt, worst, rows: r.rows };
  }
  const s = r.settings, c = r.scenario;
  io().set([s.gate, s.growth, s.scaleLimit / 100, s.rejectTime, s.alertLimit, s.timeToAlarm, s.sigmas, c.fault, c.size, c.start, c.length, c.gapStart, c.gapLength]);
  if (r.kind === "run") {
    const steps = f.run_one(r.seed);
    const [missed, alarmAt, worst] = io();
    return { missed: !!missed, alarmAt, worst, rows: io().slice(4, 4 + steps * 4) };
  }
  // A search draws other trips than the tests, so settings are not confirmed on the trips that chose them.
  f.run_batch(r.runs, r.search ? 50_001 : 1, r.search ? 1 : 0);
  const [runs, missed, alarms, p95, worst, delay, seed] = io();
  return { runs, missed, alarms, p95, worst, delay, seed, missedCouldBe: f.rate_could_be(missed, runs), alarmsCouldBe: f.rate_could_be(alarms, runs) };
}

self.onmessage = async (e: MessageEvent<{ id: number; request: Request }>) => {
  const { id, request } = e.data;
  try {
    self.postMessage({ id, reply: answer(await ready, request) });
  } catch (error) {
    self.postMessage({ id, error: error instanceof Error ? error.message : String(error) });
  }
};
