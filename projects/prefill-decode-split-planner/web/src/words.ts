import { promptStep, stepCost, type Server } from "./hardware";
import { kvBytesPerToken } from "./model";
import { gain, type Breakdown, type Verdict } from "./plan";
import type { Layout, Limits } from "./simulate";

export const layoutName = (l: Layout) =>
  l.kind === "split" ? `${l.prefill} prefill + ${l.decode} decode servers` : `${l.servers} servers that do both, up to ${l.chunk.toLocaleString("en-US")} tokens per step`;

export const seconds = (s: number) => (s >= 100 ? `${Math.round(s)} s` : s >= 1 ? `${s.toFixed(1)} s` : `${Math.round(s * 1000)} ms`);
export const ms = (v: number) => `${v < 0.05 ? "0" : v < 10 ? v.toFixed(1) : Math.round(v)} ms`;
export const percent = (v: number) => (v === Infinity ? "only the split works" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v))}%`);
export const rateText = (r: number) => (r === 0 ? "none" : r >= 100 ? r.toFixed(0) : r >= 1 ? r.toFixed(1) : r.toFixed(2));

export function headline(v: Verdict): string {
  if (v.choice === "neither") return "Neither layout meets the limits, even with one request at a time";
  if (v.choice === "split") {
    const l = v.best.split.layout;
    return l.kind === "split" ? `Split them: ${l.prefill} prefill and ${l.decode} decode servers` : "Split them";
  }
  return "Keep them together";
}

export function spread(v: Verdict, margin: number): string {
  if (v.choice === "neither") return "Loosen a limit, use faster GPUs, or put more GPUs in a server.";
  const [low, high] = [v.gains[0], v.gains[v.gains.length - 1]];
  const middle = gain(v.best);
  const span = v.gains.length > 1 && low !== high && high !== Infinity ? ` (${percent(low)} to ${percent(high)} over ${v.gains.length} drawn traces)` : "";
  if (v.choice === "split") {
    return middle === Infinity ? "Servers that do both cannot meet the limits at any rate. Split ones can."
      : `The split serves ${Math.round(middle)}% more requests on time with the same GPUs${span}.`;
  }
  if (middle < -1) return `The split serves ${Math.round(-middle)}% fewer requests on time with the same GPUs${span}.`;
  if (middle <= 1) return `Both serve the same number of requests on time${span}. A second system to run brings nothing.`;
  return `The split serves ${Math.round(middle)}% more${span}. That is not at least ${margin}% each time, so it does not pay for a second system to run.`;
}

/** Why the losing layout loses at the rate the winner still holds. */
export function why(loser: Breakdown, limits: Limits, server: Server): string[] {
  const out: string[] = [];
  const kb = Math.round(kvBytesPerToken(server.model) / 1000);
  const slowToken = loser.tpot > limits.tpot, slowFirst = loser.ttft > limits.ttft;
  if (loser.layout.kind === "together") {
    if (slowToken || loser.waited > 0.3 * loser.step) {
      out.push(`On a server that does both, each token waits ${ms(loser.waited)} for the prompts in its step, on top of ${ms(loser.step)} for the step itself.`);
      const small = 512, large = loser.layout.chunk;
      const speed = (n: number) => n / stepCost(server, promptStep(n)).seconds;
      if (slowToken && large > small && speed(small) < 0.9 * speed(large)) {
        out.push(`Smaller steps do not save it: each one still reads the weights once, so ${small} prompt tokens per step run at ${Math.round((100 * speed(small)) / speed(large))}% of the speed of ${large.toLocaleString("en-US")}.`);
      }
    }
    if (slowFirst) out.push(`Small steps keep the tokens flowing, but the prompts queue: ${seconds(loser.queued)} on average before the first token.`);
  } else {
    const largest = Math.max(loser.queued, loser.prefilled, loser.moved);
    if (slowFirst && largest === loser.moved) out.push(`Moving the KV cache takes ${seconds(loser.moved)} per request: ${kb} KB for each prompt token.`);
    else if (slowFirst) out.push(`Its ${loser.layout.prefill} prefill servers cannot keep up: a request queues ${seconds(loser.queued)} on average, while the decode servers have compute to spare that prompts cannot use.`);
    if (slowToken) out.push(`Its ${loser.layout.decode} decode servers are too full: a step alone takes ${ms(loser.step)}, reading weights and KV cache.`);
  }
  if (!out.length) out.push("At this rate both layouts are close to their limits, and small differences in load decide.");
  return out;
}
