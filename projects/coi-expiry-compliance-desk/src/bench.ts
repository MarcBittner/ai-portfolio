import { execute, STRATEGIES, summaryPipeline } from "./schema.ts";
import type { Strategy, World } from "./schema.ts";

export interface BenchRow { label: string; strategy: string; ms: number; queries: number; docsScanned: number }

const PAGE = `{ vendors(tenantId: "t-county", first: 20) { total items { name status certificates { coverage expiresOn } } } }`;

async function timed(world: World, run: () => Promise<unknown> | unknown): Promise<{ ms: number; queries: number; docsScanned: number }> {
  let best = Infinity;
  let stats = { queries: 0, docsScanned: 0 };
  for (let i = 0; i < 3; i++) {
    world.certificates.resetStats();
    const t0 = performance.now();
    await run();
    const ms = performance.now() - t0;
    if (ms < best) {
      best = ms;
      stats = { ...world.certificates.stats };
    }
  }
  return { ms: Math.round(best * 100) / 100, ...stats };
}

export async function runBench(world: World): Promise<{ certificates: number; rows: BenchRow[] }> {
  const rows: BenchRow[] = [];
  for (const s of STRATEGIES as Strategy[]) {
    const r = await timed(world, async () => {
      const res = await execute(world, s, PAGE);
      if (res.errors) throw new Error(res.errors[0].message);
    });
    rows.push({ label: "20 vendors with status and certificates", strategy: s, ...r });
  }
  const agg = await timed(world, () => world.certificates.aggregate(summaryPipeline("t-county", world.today)));
  rows.push({ label: "expiry pipeline: latest certificate per vendor and coverage", strategy: "aggregation", ...agg });
  return { certificates: world.certificates.docs.length, rows };
}
