import { type Db, connect } from "../pipeline/db.ts";
import { type Claimed, claim, finish, keepLease, release } from "../pipeline/queue.ts";
import { STEPS } from "../pipeline/steps.ts";
import { type Writer, WriterRefused, httpWriter } from "../pipeline/writer.ts";

export const SLOTS = 4;
export const LEASE_MS = 4_000;
const IDLE_MS = 150;
const sleep = (ms: number) => new Promise((f) => setTimeout(f, ms));

/** Four slots take steps from the table until the signal says stop. */
export async function work(db: Db, writer: Writer, o: { signal: AbortSignal; pid?: number; slots?: number; leaseMs?: number }) {
  const lease = o.leaseMs ?? LEASE_MS;
  const pid = o.pid ?? process.pid;
  const held = new Set<Claimed>();
  const beat = setInterval(() => { keepLease(db, [...held], lease).catch((e) => console.error("lease:", e.message)); }, lease / 4);
  const slot = async () => {
    while (!o.signal.aborted) {
      let c: Claimed | null = null;
      try {
        c = await claim(db, pid, lease);
        if (!c) { await sleep(IDLE_MS); continue; }
        held.add(c);
        await finish(db, c, await STEPS[c.name]({ db, writer }, c));
      } catch (e) {
        if (!(e instanceof WriterRefused)) console.error(c ? `${c.key}:` : "claim:", (e as Error).message);
        if (c) await release(db, c, e instanceof WriterRefused ? "refused" : "failed").catch(() => {});
        await sleep(IDLE_MS);
      } finally {
        if (c) held.delete(c);
      }
    }
  };
  await Promise.all(Array.from({ length: o.slots ?? SLOTS }, slot));
  clearInterval(beat);
}

if (import.meta.main) {
  const db = connect(process.env.DATABASE_URL, SLOTS + 1);
  const url = process.env.WRITER_URL;
  if (!url) throw new Error("WRITER_URL is not set");
  await db.query("insert into worker (pid, clock_at) values ($1, night_clock())", [process.pid]);
  const stop = new AbortController();
  process.on("SIGTERM", () => stop.abort());
  await work(db, httpWriter(url), { signal: stop.signal });
  await db.end();
}
