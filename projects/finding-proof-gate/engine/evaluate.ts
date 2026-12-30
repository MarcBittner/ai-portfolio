import { drawFaults, prompt, scripted, seeded } from "./agent.js";
import { runFinding } from "./orchestrator.js";
import { ENDPOINTS } from "./target.js";

export interface Settings {
  runs: number;
  garbled: number;
  slow: number;
  attempts: number;
  seed: number;
  fixed?: ReadonlySet<string>;
}

export interface Score {
  name: string;
  accepted: number;
  right: number;
  wrong: number;
  missed: number;
  precision: number | null;
  recall: number | null;
  precisionRange: [number, number] | null;
}

/** 95 % Wilson interval. */
export function wilson(k: number, n: number): [number, number] {
  const z = 1.96;
  const p = k / n;
  const mid = p + (z * z) / (2 * n);
  const half = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  const div = 1 + (z * z) / n;
  return [Math.max(0, (mid - half) / div), Math.min(1, (mid + half) / div)];
}

export async function evaluate(s: Settings) {
  const random = seeded(s.seed);
  const fixed = s.fixed ?? new Set<string>();
  const names = ["Accept every claim", "Accept what looks convincing", "Accept only replayed proof"];
  const tally = names.map(() => ({ right: 0, wrong: 0, missed: 0 }));
  const perEndpoint = ENDPOINTS.map((e) => ({ id: e.id, real: e.flaw !== null && !fixed.has(e.id), runs: 0, all: 0, convincing: 0, proof: 0 }));
  let unusable = 0;
  let retried = 0;
  for (let i = 0; i < s.runs; i += 1) {
    const k = i % ENDPOINTS.length;
    const e = ENDPOINTS[k]!;
    const faults = drawFaults(random, s.garbled, s.slow, s.attempts);
    const out = await runFinding(scripted(e, faults), prompt(e), { fixed, attempts: s.attempts, timeoutMs: 1, random });
    const row = perEndpoint[k]!;
    row.runs += 1;
    if (out.verdict === "unusable") unusable += 1;
    else if (out.attempts > 1) retried += 1;
    const accepted = [out.report !== null, out.convincing, out.verdict === "proven"];
    accepted.forEach((yes, j) => {
      const t = tally[j]!;
      if (yes && row.real) t.right += 1;
      else if (yes) t.wrong += 1;
      else if (row.real) t.missed += 1;
    });
    if (accepted[0]) row.all += 1;
    if (accepted[1]) row.convincing += 1;
    if (accepted[2]) row.proof += 1;
  }
  const scores: Score[] = names.map((name, j) => {
    const t = tally[j]!;
    const accepted = t.right + t.wrong;
    const real = t.right + t.missed;
    return {
      name, ...t, accepted,
      precision: accepted ? t.right / accepted : null,
      recall: real ? t.right / real : null,
      precisionRange: accepted ? wilson(t.right, accepted) : null,
    };
  });
  return { scores, perEndpoint, unusable, retried, runs: s.runs };
}
