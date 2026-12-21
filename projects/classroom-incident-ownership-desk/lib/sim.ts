export type District = "metro" | "rural";
export interface LogLine {
  t: number;
  district: District;
  route: string;
  status: number;
  ms: number;
  release: string;
  key: string;
  attempt: number;
  note?: string;
}
export interface Deploy {
  t: number;
  release: string;
  summary: string;
}

export const DEPLOYS: Deploy[] = [
  { t: 0, release: "v141", summary: "Baseline release" },
  { t: 40, release: "v142", summary: "Submission handler: move dedupe to the client queue, drop server idempotency check" },
];

export function prng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function releaseAt(t: number): string {
  let cur = DEPLOYS[0].release;
  for (const d of DEPLOYS) if (t >= d.t) cur = d.release;
  return cur;
}

const VOLUME: Record<District, number> = { metro: 40, rural: 20 };

export function generateLogs(seed = 7, minutes = 60): LogLine[] {
  const rnd = prng(seed);
  const out: LogLine[] = [];
  let n = 0;
  for (let t = 0; t < minutes; t++) {
    const release = releaseAt(t);
    for (const district of ["metro", "rural"] as District[]) {
      for (let i = 0; i < VOLUME[district]; i++) {
        const key = `k${seed}-${n++}`;
        const slowLink = district === "rural";
        const base = slowLink ? 900 + rnd() * 1400 : 120 + rnd() * 260;
        const timedOut = release === "v142" && slowLink && rnd() < 0.5;
        if (!timedOut) {
          out.push({ t, district, route: "POST /api/submissions", status: rnd() < 0.002 ? 500 : 201, ms: Math.round(base), release, key, attempt: 1 });
          continue;
        }
        out.push({ t, district, route: "POST /api/submissions", status: 504, ms: 5000, release, key, attempt: 1, note: "client timeout at 5s, server write completed" });
        out.push({ t, district, route: "POST /api/submissions", status: 201, ms: Math.round(base), release, key, attempt: 2, note: "retry accepted, no dedupe" });
      }
    }
  }
  return out;
}

export interface MinuteStat {
  t: number;
  total: number;
  errors: number;
  rate: number;
}

export function perMinute(logs: LogLine[], minutes = 60): MinuteStat[] {
  const stats: MinuteStat[] = Array.from({ length: minutes }, (_, t) => ({ t, total: 0, errors: 0, rate: 0 }));
  for (const l of logs) {
    const s = stats[l.t];
    if (!s) continue;
    s.total++;
    if (l.status >= 500) s.errors++;
  }
  for (const s of stats) s.rate = s.total ? s.errors / s.total : 0;
  return stats;
}
