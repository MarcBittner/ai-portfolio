// Seeded queueing simulation: the same inputs give the same numbers on every machine.
export type DesignId = "inline" | "queue" | "workflow";
export type ProfileId = "normal" | "spike" | "slow_processor";

export const DESIGNS: { id: DesignId; name: string; parts: number; how: string }[] = [
  { id: "inline", name: "Everything in the request", parts: 1, how: "The Subscribe request charges the card, sends the email and fires the pixel before it replies." },
  { id: "queue", name: "Outbox and queue", parts: 3, how: "The request saves the subscriber and an outbox row, then replies. Workers charge, email and count from a queue (SQS or Kafka)." },
  { id: "workflow", name: "Workflow engine", parts: 5, how: "The request starts a durable workflow (Temporal style) that runs each step with its own retries." },
];

export const PROFILES: { id: ProfileId; name: string; story: string }[] = [
  { id: "normal", name: "Normal day", story: "15 signups a second." },
  { id: "spike", name: "Promo spike", story: "15 signups a second, then 120 a second for 30 seconds." },
  { id: "slow_processor", name: "Slow payment processor", story: "15 signups a second while payment calls take about 3 seconds." },
];

export const SLO = { p95_ms: 500, error_pct: 0.5, active_p95_s: 60 };
const WEB_SLOTS = 32;
const WORKER_SLOTS = 40;
const TIMEOUT_MS = 5000;
const APDEX_T = 500;
const SECONDS = 120;

export type Result = {
  design: DesignId; profile: ProfileId; requests: number;
  p50_ms: number; p95_ms: number; p99_ms: number; apdex: number; error_pct: number;
  active_p95_s: number; peak_backlog: number; meets_slo: boolean;
};

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const percentile = (sorted: number[], p: number) => sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))] ?? 0;

function takeSlot(slots: number[], ready: number): number {
  let best = 0;
  for (let i = 1; i < slots.length; i++) if (slots[i]! < slots[best]!) best = i;
  return best;
}

export function simulate(design: DesignId, profile: ProfileId): Result {
  const random = rng(profile.length * 7919);
  const jitter = (mean: number) => mean * (0.6 + 0.4 * -Math.log(1 - random()));
  const web: number[] = new Array(WEB_SLOTS).fill(0);
  const workers: number[] = new Array(WORKER_SLOTS).fill(0);
  const latencies: number[] = [];
  const activeAfter: number[] = [];
  const starts: number[] = [];
  const arrivals: number[] = [];
  let errors = 0;
  let satisfied = 0;
  let tolerating = 0;

  let t = 0;
  while (t < SECONDS * 1000) {
    const rate = profile === "spike" && t >= 30_000 && t < 60_000 ? 120 : 15;
    t += (-Math.log(1 - random()) / rate) * 1000;
    const db = jitter(25);
    const pay = jitter(profile === "slow_processor" ? 3000 : 280);
    const side = jitter(110) + jitter(70);
    const request = design === "inline" ? db + pay + side : design === "queue" ? db + jitter(8) : db + jitter(70);

    const w = takeSlot(web, t);
    const start = Math.max(t, web[w]!);
    const waited = start - t;
    // A request whose caller already gave up is dropped when its turn comes.
    if (waited >= TIMEOUT_MS) {
      errors++;
      latencies.push(TIMEOUT_MS);
      continue;
    }
    web[w] = start + request;
    const latency = waited + request;
    latencies.push(Math.min(latency, TIMEOUT_MS));
    if (latency >= TIMEOUT_MS) errors++;
    else if (latency <= APDEX_T) satisfied++;
    else if (latency <= 4 * APDEX_T) tolerating++;

    if (design === "inline") {
      if (latency < TIMEOUT_MS) activeAfter.push(latency / 1000);
    } else {
      const saved = start + request;
      const step = design === "workflow" ? 45 : 0;
      const k = takeSlot(workers, saved);
      const began = Math.max(saved, workers[k]!);
      workers[k] = began + pay + side + 3 * step;
      activeAfter.push((began + pay + step - t) / 1000);
      arrivals.push(saved);
      starts.push(began);
    }
  }

  const s = [...starts].sort((a, b) => a - b);
  const q = [...arrivals].sort((a, b) => a - b);
  let peak = 0;
  for (let i = 0, j = 0; i < q.length; i++) {
    while (j < s.length && s[j]! <= q[i]!) j++;
    peak = Math.max(peak, i + 1 - j);
  }

  latencies.sort((a, b) => a - b);
  activeAfter.sort((a, b) => a - b);
  const n = latencies.length;
  const r = {
    design, profile, requests: n,
    p50_ms: Math.round(percentile(latencies, 50)),
    p95_ms: Math.round(percentile(latencies, 95)),
    p99_ms: Math.round(percentile(latencies, 99)),
    apdex: Math.round(((satisfied + tolerating / 2) / n) * 100) / 100,
    error_pct: Math.round((errors / n) * 1000) / 10,
    active_p95_s: Math.round(percentile(activeAfter, 95) * 10) / 10,
    peak_backlog: peak,
  };
  return { ...r, meets_slo: r.p95_ms <= SLO.p95_ms && r.error_pct <= SLO.error_pct && r.active_p95_s <= SLO.active_p95_s };
}

export function dashboard() {
  return PROFILES.flatMap((p) => DESIGNS.map((d) => simulate(d.id, p.id)));
}

/** Code makes the call: among designs that meet the targets under every kind of traffic, take the one with the fewest moving parts. */
export function recommend(results = dashboard()) {
  const passing = DESIGNS.filter((d) => results.filter((r) => r.design === d.id).every((r) => r.meets_slo)).sort((a, b) => a.parts - b.parts);
  return { pick: passing[0] ?? null, passing: passing.map((d) => d.id) };
}
