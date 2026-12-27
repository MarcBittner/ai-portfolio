import { activeParams, expertsHit, kvBytesPerToken, totalParams, type Model } from "./model";

export interface Gpu {
  id: string;
  /** Dense peak, in 1e12 operations a second. */
  tflops16: number;
  tflops8: number;
  memoryTBs: number;
  memoryGB: number;
  /** Each way, to the other GPUs of the server. */
  linkGBs: number;
}

/** Peak figures from the makers' data sheets, without sparsity. */
export const GPUS: Gpu[] = [
  { id: "H100 SXM", tflops16: 989, tflops8: 1979, memoryTBs: 3.35, memoryGB: 80, linkGBs: 450 },
  { id: "H200 SXM", tflops16: 989, tflops8: 1979, memoryTBs: 4.8, memoryGB: 141, linkGBs: 450 },
  { id: "MI300X", tflops16: 1307, tflops8: 2614, memoryTBs: 5.3, memoryGB: 192, linkGBs: 448 },
];

export type Weights = "bf16" | "fp8" | "int4";
const WEIGHT_BYTES: Record<Weights, number> = { bf16: 2, fp8: 1, int4: 0.5 };

export interface Server {
  model: Model;
  gpu: Gpu;
  /** GPUs that hold one copy of the model. */
  gpus: number;
  weights: Weights;
  /** Share of the peak that real kernels reach. */
  computeShare: number;
  memoryShare: number;
}

/** Time of one step outside the kernels: scheduler, sampling, launch. */
const STEP_OVERHEAD = 0.001;
/** Start-up of one all-reduce between GPUs. */
const REDUCE_LATENCY = 8e-6;

export const weightBytes = (s: Server) => totalParams(s.model) * WEIGHT_BYTES[s.weights];

/** Tokens of KV cache that fit beside the weights; a tenth of the memory is kept free. */
export const kvRoom = (s: Server) =>
  Math.floor((s.gpus * s.gpu.memoryGB * 1e9 * 0.9 - weightBytes(s)) / kvBytesPerToken(s.model));

export interface Step {
  /** Prompt tokens computed in this step. */
  prompt: number;
  /** Sum over those tokens of how many earlier tokens each one looks at. */
  promptLooks: number;
  /** Cached tokens read for the prompts, each once. */
  promptPast: number;
  /** Requests that each get one new token, and the tokens they look at together. */
  decodes: number;
  context: number;
}

export interface Cost {
  seconds: number;
  compute: number;
  memory: number;
  between: number;
}

/**
 * A roofline per group of kernels: each takes as long as its arithmetic or its memory traffic,
 * whichever is longer. Weights are read once per step, however many tokens share it. That is why
 * a prompt is bound by arithmetic and a token at a time is bound by memory.
 */
export function stepCost(s: Server, step: Step): Cost {
  const m = s.model;
  const tokens = step.prompt + step.decodes;
  if (tokens === 0) return { seconds: 0, compute: 0, memory: 0, between: 0 };
  const flops16 = s.gpus * s.gpu.tflops16 * 1e12 * s.computeShare;
  const flops = s.weights === "fp8" ? s.gpus * s.gpu.tflops8 * 1e12 * s.computeShare : flops16;
  const bytes = s.gpus * s.gpu.memoryTBs * 1e12 * s.memoryShare;

  const layerFlops = (2 * activeParams(m) * tokens) / flops;
  const read = m.fixedParams + m.sparseLayers * expertsHit(m, tokens) * m.expertParams;
  const layerBytes = (read * WEIGHT_BYTES[s.weights]) / bytes;

  const looks = step.promptLooks + step.context;
  const attentionFlops = (2 * m.layers * (m.keyWidth + m.valueWidth) * looks) / flops16;
  const attentionBytes = (kvBytesPerToken(m) * (step.promptPast + step.context)) / bytes;

  let compute = 0, memory = 0;
  if (layerFlops >= layerBytes) compute += layerFlops; else memory += layerBytes;
  if (attentionFlops >= attentionBytes) compute += attentionFlops; else memory += attentionBytes;

  let between = STEP_OVERHEAD;
  if (s.gpus > 1) {
    const reduced = (2 * (s.gpus - 1)) / s.gpus * tokens * m.hidden * 2;
    between += 2 * m.layers * (REDUCE_LATENCY + reduced / (s.gpu.linkGBs * 1e9));
  }
  return { seconds: compute + memory + between, compute, memory, between };
}

export const promptStep = (tokens: number, past = 0): Step => ({
  prompt: tokens, promptLooks: tokens * (past + tokens / 2), promptPast: past, decodes: 0, context: 0,
});

/** Seconds to move the KV cache of n tokens from one server to another. */
export const transferSeconds = (m: Model, tokens: number, gbit: number) => (kvBytesPerToken(m) * tokens * 8) / (gbit * 1e9);

export interface Measured {
  /** Prompt tokens a second for one server on 2,048-token prompts. */
  promptRate?: number;
  /** Milliseconds per step with 32 requests of 2,000 tokens each. */
  decodeMs?: number;
}
export const PROBE_PROMPT = promptStep(2048);
export const PROBE_DECODE: Step = { prompt: 0, promptLooks: 0, promptPast: 0, decodes: 32, context: 64_000 };

export class BadMeasurement extends Error {}

/** Find the shares of the peak that make the formula hit two measured numbers. */
export function fit(s: Server, seen: Measured): Server {
  const solve = (server: Server, key: "computeShare" | "memoryShare", step: Step, target: number, what: string): Server => {
    const at = (share: number) => stepCost({ ...server, [key]: share }, step).seconds;
    if (at(1) > target) throw new BadMeasurement(`${what} is faster than this hardware can go at its peak. Check the number, the GPU count and the weight format.`);
    if (at(0.02) < target) throw new BadMeasurement(`${what} is more than 50 times slower than the peak. Check the number and its unit.`);
    let low = 0.02, high = 1;
    for (let i = 0; i < 50; i++) {
      const mid = (low + high) / 2;
      if (at(mid) > target) low = mid; else high = mid;
    }
    return { ...server, [key]: high };
  };
  let out = s;
  // Two rounds, because each number leans a little on the other share.
  for (let i = 0; i < 2; i++) {
    if (seen.decodeMs) out = solve(out, "memoryShare", PROBE_DECODE, seen.decodeMs / 1000, "The decode step");
    if (seen.promptRate) out = solve(out, "computeShare", PROBE_PROMPT, 2048 / seen.promptRate, "The prompt speed");
  }
  return out;
}
