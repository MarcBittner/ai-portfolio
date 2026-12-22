import type { NextApiRequest, NextApiResponse } from "next";
import { decide, type Bucket, type Stats } from "../../lib/experiment";

const GATEWAY = process.env.GATEWAY_URL ?? "http://127.0.0.1:8080";
const MEMBERS = 400;
const PARALLEL = 6;
const EMPTY: Bucket = { count: 0, errors: 0, conversions: 0, latencies: [] };

let running: Promise<unknown> | null = null;

async function run(cache: boolean) {
  await fetch(`${GATEWAY}/gateway/reset`, { method: "POST" });
  let next = 0;
  await Promise.all(
    Array.from({ length: PARALLEL }, async () => {
      while (next < MEMBERS) {
        const id = `m-${String(++next).padStart(4, "0")}`;
        const r = await fetch(`${GATEWAY}/api/store/addon?cache=${cache ? 1 : 0}`, { method: "POST", headers: { "x-member-id": id } });
        await r.arrayBuffer();
      }
    }),
  );
  const stats = (await (await fetch(`${GATEWAY}/gateway/stats`)).json()) as Stats;
  return decide(stats["addon|A"] ?? EMPTY, stats["addon|B"] ?? EMPTY);
}

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  if (req.method !== "POST") return res.status(405).end();
  if (running) return res.status(409).json({ error: "Another visitor's run is in progress. Try again in a moment." });
  try {
    const job = run(req.body?.cache === true);
    running = job;
    res.status(200).json(await job);
  } catch {
    res.status(502).json({ error: "The gateway did not answer." });
  } finally {
    running = null;
  }
}
