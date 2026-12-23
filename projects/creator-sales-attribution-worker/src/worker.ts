import { setTimeout as sleep } from "node:timers/promises";
import { migrate, openPool } from "./db.ts";
import { claim, settle } from "./queue.ts";

const pool = openPool();
const name = `worker process ${process.pid}`;
await migrate(pool);

for (;;) {
  try {
    await pool.query("update control set beat = clock_timestamp()");
    const job = await claim(pool, name);
    if (!job) {
      await sleep(250);
      continue;
    }
    await sleep(120);
    await settle(pool, job, undefined, async () => {
      const armed = await pool.query("update control set crash_next = false, killed_on = $1 where crash_next returning 1", [job.order_id]);
      if (armed.rowCount) {
        await pool.query("insert into trace (order_id, note) values ($1,$2)", [
          job.order_id,
          `${name} was killed after writing the money but before saving it`,
        ]);
        process.exit(1);
      }
    });
  } catch (e) {
    console.error("worker:", e instanceof Error ? e.message : e);
    await sleep(1000);
  }
}
