import { PGlite } from "@electric-sql/pglite";

const ROWS = 200_000;
const QUERY = "select seq, body from history where conversation_id = 42 and seq < 150 order by seq desc limit 30";
const INDEX = "create index history_page on history (conversation_id, seq desc)";

export type Plan = { ms: number; node: string; rowsDiscarded: number; text: string };
export type Plans = { rows: number; query: string; index: string; without: Plan; with: Plan };

async function explain(db: PGlite): Promise<Plan> {
  const { rows } = await db.query<{ "QUERY PLAN": string }>(`explain (analyze, buffers) ${QUERY}`);
  const text = rows.map((r) => r["QUERY PLAN"]).join("\n");
  return {
    ms: Number(text.match(/Execution Time: ([\d.]+)/)?.[1] ?? 0),
    node: text.match(/(Index Scan[^(]*|Seq Scan[^(]*|Bitmap Heap Scan[^(]*)/)?.[1].trim() ?? "",
    rowsDiscarded: Number(text.match(/Rows Removed by Filter: (\d+)/)?.[1] ?? 0),
    text,
  };
}

export async function comparePlans(): Promise<Plans> {
  const db = new PGlite();
  try {
    await db.exec("set enable_seqscan = on");
    await db.exec(`create table history (conversation_id int not null, seq int not null, body text not null);
      insert into history select g % 1000, g / 1000, 'message ' || g from generate_series(1, ${ROWS}) g;
      analyze history;`);
    const without = await explain(db);
    await db.exec(`${INDEX}; analyze history;`);
    return { rows: ROWS, query: QUERY, index: INDEX, without, with: await explain(db) };
  } finally {
    await db.close();
  }
}
