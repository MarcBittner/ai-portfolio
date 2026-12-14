import type { Filter } from "./search.ts";
import { type Index } from "./search.ts";

const MIX: Filter[] = [
  { text: "sales", seniority: ["director", "vp"] },
  { industry: ["fintech"], state: ["NY", "CA"], email: ["valid"] },
  { text: "engineering manager", size: ["1000+"] },
  { seniority: ["c-level"], verifiedWithinDays: 30 },
  { text: "revenue operations" },
];

export async function loadTest(index: Index, concurrent: number, rounds: number) {
  const lat: number[] = [];
  const t0 = performance.now();
  const worker = async (w: number) => {
    for (let i = 0; i < rounds; i++) {
      const s = performance.now();
      index.search({ filter: MIX[(w + i) % MIX.length]!, limit: 20 });
      lat.push(performance.now() - s);
      await new Promise((r) => setImmediate(r));
    }
  };
  await Promise.all(Array.from({ length: concurrent }, (_, w) => worker(w)));
  const wall = performance.now() - t0;
  lat.sort((a, b) => a - b);
  const q = (p: number) => Math.round(lat[Math.min(lat.length - 1, Math.floor(p * lat.length))]! * 100) / 100;
  return { requests: lat.length, concurrent, wallMs: Math.round(wall), qps: Math.round((lat.length / wall) * 1000), p50: q(0.5), p95: q(0.95), p99: q(0.99) };
}
