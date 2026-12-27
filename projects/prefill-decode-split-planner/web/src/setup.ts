/** What the reader sets, and how it becomes a fleet and a trace. */

import { BadMeasurement, fit, GPUS, kvRoom, weightBytes, type Server, type Weights } from "./hardware";
import { readConfig, type Model } from "./model";
import { CONFIGS, preset } from "./models";
import type { Fleet } from "./plan";
import { draw, readLog, WORKLOADS, type Request, type Workload } from "./traffic";

export interface Setup {
  workload: Workload;
  model: string;
  config: string;
  gpu: string;
  gpus: number;
  servers: number;
  weights: Weights;
  gbit: number;
  streamed: boolean;
  margin: number;
  gpuHour: number;
  promptRate: number;
  decodeMs: number;
  log: string;
}

export const SAMPLE: Setup = {
  workload: WORKLOADS[1], model: "DeepSeek-V3", config: "", gpu: "H200 SXM", gpus: 8, servers: 8, weights: "fp8",
  gbit: 400, streamed: true, margin: 10, gpuHour: 2.5, promptRate: 0, decodeMs: 0, log: "",
};

export const OWN = "Your config.json";
export const MODELS = [...Object.keys(CONFIGS), OWN];

export class BadSetup extends Error {}

const LIMITS: [string, (s: Setup) => number, number, number, boolean][] = [
  ["Prompt tokens", (s) => s.workload.prompt, 1, 60_000, true],
  ["Answer tokens", (s) => s.workload.output, 1, 8_000, true],
  ["Cached share", (s) => s.workload.cachedShare * 100, 0, 99, false],
  ["First token limit", (s) => s.workload.ttftMs, 10, 120_000, false],
  ["Per token limit", (s) => s.workload.tpotMs, 2, 1_000, false],
  ["GPUs per server", (s) => s.gpus, 1, 16, true],
  ["Servers", (s) => s.servers, 2, 16, true],
  ["Network per GPU", (s) => s.gbit, 1, 3_200, false],
  ["Least gain", (s) => s.margin, 0, 1_000, false],
  ["Price per GPU hour", (s) => s.gpuHour, 0, 1_000, false],
  ["Measured prompt speed", (s) => s.promptRate, 0, 1e8, false],
  ["Measured decode step", (s) => s.decodeMs, 0, 1e5, false],
];

export interface Ready {
  model: Model;
  fleet: Fleet;
  /** Three drawn traces, or the reader's log once. */
  traces: Request[][];
  logRate: number | null;
  meanTokens: number;
}

export function prepare(s: Setup): Ready {
  for (const [name, get, low, high, whole] of LIMITS) {
    const v = get(s);
    if (!Number.isFinite(v) || v < low - 1e-9 || v > high + 1e-9 || (whole && !Number.isInteger(v))) {
      throw new BadSetup(`${name} must be ${whole ? "a whole number " : ""}from ${low.toLocaleString("en-US")} to ${high.toLocaleString("en-US")}.`);
    }
  }
  if (s.model === OWN && !s.config.trim()) throw new BadSetup("Paste a config.json under “Your own model, log and measurements”.");
  const model = s.model === OWN ? readConfig(s.config) : preset(s.model);
  let server: Server = {
    model, gpu: GPUS.find((g) => g.id === s.gpu) ?? GPUS[0], gpus: s.gpus, weights: s.weights, computeShare: 0.5, memoryShare: 0.6,
  };
  if (kvRoom(server) < 1000) {
    const gb = (b: number) => `${Math.round(b / 1e9).toLocaleString("en-US")} GB`;
    throw new BadSetup(`The weights take ${gb(weightBytes(server))} and one server has ${gb(s.gpus * server.gpu.memoryGB * 1e9)}. Use more GPUs per server or a smaller weight format.`);
  }
  if (s.promptRate || s.decodeMs) {
    try {
      server = fit(server, { promptRate: s.promptRate || undefined, decodeMs: s.decodeMs || undefined });
    } catch (err) {
      if (err instanceof BadMeasurement) throw new BadSetup(err.message);
      throw err;
    }
  }
  const log = s.log.trim() ? readLog(s.log) : null;
  const traces = log ? [log.requests] : [1, 2, 3].map((seed) => draw(s.workload, 400, seed));
  const all = traces.flat();
  return {
    model, traces, logRate: log?.rate ?? null,
    meanTokens: all.reduce((n, r) => n + r.prompt + r.output, 0) / all.length,
    fleet: {
      server, servers: s.servers, links: { gbit: s.gbit, streamed: s.streamed },
      limits: { ttft: s.workload.ttftMs / 1000, tpot: s.workload.tpotMs / 1000 },
    },
  };
}

export const PROMPTS = [500, 1000, 2000, 4000, 8000, 16000, 32000];
export const OUTPUTS = [1000, 500, 250, 100, 30];
