import type { Endpoint, Write } from "./log";

/** "visits:insert" or "visits:update:status,paid" */
const w = (s: string): Write => { const [table, op, cols] = s.split(":"); return { table, ops: [op], cols: cols ? cols.split(",") : [], locked: false }; };
export const ep = (id: string, txs: [number, ...string[]][], reads: string[] = [], calls = 10): Endpoint => ({
  id, calls, failed: 0, txs: txs.map(([count, ...ws]) => ({ count, writes: ws.map(w) })),
  reads: reads.map((r) => ({ table: r.replace("!", ""), count: 1, fresh: r.endsWith("!") })),
});
