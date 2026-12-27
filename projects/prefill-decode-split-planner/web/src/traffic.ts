/** Requests: drawn from a described workload, or read from a log. */

export interface Request {
  /** Seconds from the start at a rate of one request a second; the simulator squeezes it. */
  at: number;
  prompt: number;
  /** Leading prompt tokens whose KV is already cached on the prefill side. */
  cached: number;
  output: number;
}

export interface Workload {
  id: string;
  name: string;
  prompt: number;
  output: number;
  /** Share of the prompt that is already in the prefix cache. */
  cachedShare: number;
  /** Spread of the lengths: standard deviation of their logarithm. */
  spread: number;
  ttftMs: number;
  tpotMs: number;
}

export const WORKLOADS: Workload[] = [
  { id: "chat", name: "Chat", prompt: 1200, output: 300, cachedShare: 0, spread: 0.7, ttftMs: 1000, tpotMs: 40 },
  { id: "documents", name: "Long documents", prompt: 12000, output: 250, cachedShare: 0, spread: 0.5, ttftMs: 6000, tpotMs: 40 },
  { id: "agent", name: "Multi-turn agent", prompt: 30000, output: 400, cachedShare: 0.9, spread: 0.6, ttftMs: 3000, tpotMs: 40 },
];

/** Small seeded generator, so that each run can be repeated. */
export function random(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const MAX_TOKENS = 200_000;

export function draw(w: Pick<Workload, "prompt" | "output" | "cachedShare" | "spread">, count: number, seed = 1): Request[] {
  const next = random(seed);
  const normal = () => Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next());
  // The median is shifted so that the mean stays at the number the reader typed.
  const length = (mean: number) => {
    const x = Math.exp(Math.log(mean) - w.spread ** 2 / 2 + w.spread * normal());
    return Math.min(MAX_TOKENS, Math.max(1, Math.round(Math.min(x, 6 * mean))));
  };
  let at = 0;
  return Array.from({ length: count }, () => {
    at += -Math.log(1 - next());
    const prompt = length(w.prompt);
    return { at, prompt, cached: Math.min(prompt - 1, Math.floor(prompt * w.cachedShare)), output: length(w.output) };
  });
}

export class BadLog extends Error {}
export const MAX_REQUESTS = 5000;
const COLUMNS = ["arrival_s", "prompt_tokens", "output_tokens"];

/** CSV with arrival_s, prompt_tokens, output_tokens and, if known, cached_tokens. */
export function readLog(text: string): { requests: Request[]; rate: number } {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).map((l) => l.trim());
  const first = lines.findIndex((l) => l);
  if (first < 0) throw new BadLog(`The log is empty. The first line must name ${COLUMNS.join(", ")}.`);
  const head = lines[first].split(",").map((h) => h.trim().toLowerCase());
  const missing = COLUMNS.filter((c) => !head.includes(c));
  if (missing.length) throw new BadLog(`The first line has no column ${missing.join(", ")}.`);
  const at = (row: string[], name: string) => row[head.indexOf(name)]?.trim() ?? "";
  const out: Request[] = [];
  lines.slice(first + 1).forEach((line, i) => {
    if (!line) return;
    const n = first + i + 2;
    const row = line.split(",");
    const number = (name: string, low: number, high: number, whole: boolean) => {
      const raw = at(row, name), v = Number(raw);
      if (raw === "" || !Number.isFinite(v)) throw new BadLog(`Line ${n}: ${name} is "${raw.slice(0, 30)}", which is not a number.`);
      if (v < low || v > high || (whole && !Number.isInteger(v))) throw new BadLog(`Line ${n}: ${name} is ${v}. It must be ${whole ? "a whole number " : ""}from ${low} to ${high}.`);
      return v;
    };
    const prompt = number("prompt_tokens", 1, MAX_TOKENS, true);
    const cached = head.includes("cached_tokens") && at(row, "cached_tokens") !== "" ? number("cached_tokens", 0, MAX_TOKENS, true) : 0;
    if (cached > prompt) throw new BadLog(`Line ${n}: more tokens are cached than the prompt has.`);
    out.push({ at: number("arrival_s", 0, 1e10, false), prompt, cached: Math.min(cached, prompt - 1), output: number("output_tokens", 1, MAX_TOKENS, true) });
    if (out.length > MAX_REQUESTS) throw new BadLog(`The log has more than ${MAX_REQUESTS} requests. Send a busy part of it.`);
  });
  if (out.length < 50) throw new BadLog(`The log has ${out.length} requests. At least 50 are needed to say anything about a tail.`);
  out.sort((a, b) => a.at - b.at);
  const start = out[0].at, span = out[out.length - 1].at - start;
  if (span <= 0) throw new BadLog("All requests arrive at the same second. The log needs real arrival times.");
  const rate = (out.length - 1) / span;
  // Same gaps, stretched to one request a second on average.
  return { requests: out.map((r) => ({ ...r, at: (r.at - start) * rate })), rate };
}
