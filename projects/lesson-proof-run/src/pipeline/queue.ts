import { type Db, type Tx, tx } from "./db.ts";
import { type Outcome, type Step, type StepName, asksWriter, stepKey } from "./steps.ts";

export const REFUSALS_BEFORE_PAUSE = 5;
/** While the writer is down it is asked once every 20 minutes of clock time. */
export const PAUSE_MINUTES = 20;

export type Claimed = Step & { id: number; key: string; token: string; ledger: number };

export async function enqueue(t: Tx | Db, steps: Step[]) {
  for (const s of steps) {
    await t.query("insert into step (key, subject, name, input, asks_writer, due_at, not_before) values ($1, $2, $3, $4, $5, $6, $7) on conflict (key) do nothing",
      [stepKey(s), s.subject, s.name, JSON.stringify(s.input), asksWriter(s.name), s.dueAt, s.notBefore ?? null]);
  }
}

/** Takes the next step: the one whose child starts soonest. Skips rows that another worker is taking right now. */
export async function claim(db: Db, pid: number, leaseMs: number): Promise<Claimed | null> {
  return tx(db, async (t) => {
    const night = async (lock: string) => (await t.query(`select refusals, ask_again_at <= night_clock() as due, started_at is not null and finished_at is null as open from night where id = 1${lock}`)).rows[0];
    let n = await night("");
    if (!n?.open) return null;
    let mayAsk = true;
    let probe = false;
    if (n.refusals > 0) {
      // After a refusal the workers take turns here, so that five refusals mean five calls and not eight.
      n = await night(" for update");
      const asking = (await t.query("select count(*) from step where asks_writer and status = 'running' and lease_until > clock_timestamp()")).rows[0].count;
      probe = n.refusals >= REFUSALS_BEFORE_PAUSE;
      mayAsk = probe ? n.due && asking === 0 : n.refusals + asking < REFUSALS_BEFORE_PAUSE;
    }
    const { rows } = await t.query(
      `update step set status = 'running', lease_token = gen_random_uuid(), lease_until = clock_timestamp() + $1 * interval '1 millisecond'
       where id = (
         select id from step
         where (status = 'ready' or (status = 'running' and lease_until < clock_timestamp()))
           and (not_before is null or not_before <= (select night_clock()))
           and ($2 or not asks_writer)
         order by due_at, id limit 1
         for update skip locked)
       returning id, key, subject, name, input, asks_writer, due_at, lease_token`,
      [leaseMs, mayAsk],
    );
    const s = rows[0];
    if (!s) return null;
    if (probe && s.asks_writer) await t.query(`update night set ask_again_at = night_clock() + interval '${PAUSE_MINUTES} minutes' where id = 1`);
    // An open row for this step means that an earlier worker died with it.
    await t.query("update ledger set outcome = 'lost', ended_at = clock_timestamp() where step_id = $1 and outcome is null", [s.id]);
    const l = await t.query("insert into ledger (step_id, step_key, subject, name, asks_writer, worker_pid) values ($1, $2, $3, $4, $5, $6) returning id", [s.id, s.key, s.subject, s.name, s.asks_writer, pid]);
    return { id: s.id, key: s.key, subject: s.subject, name: s.name as StepName, input: s.input, dueAt: s.due_at, token: s.lease_token, ledger: l.rows[0].id };
  });
}

export async function keepLease(db: Db, held: Claimed[], leaseMs: number) {
  if (held.length) await db.query("update step set lease_until = clock_timestamp() + $1 * interval '1 millisecond' where status = 'running' and lease_token = any($2::uuid[])", [leaseMs, held.map((h) => h.token)]);
}

/** Stores the result, the next steps and the end of this step in one transaction. False when the lease was lost. */
export async function finish(db: Db, c: Claimed, out: Outcome): Promise<boolean> {
  return tx(db, async (t) => {
    const mine = await t.query("select 1 from step where id = $1 and lease_token = $2 and status = 'running' for update", [c.id, c.token]);
    if (!mine.rowCount) {
      await t.query("update ledger set outcome = 'lost', ended_at = clock_timestamp() where id = $1 and outcome is null", [c.ledger]);
      return false;
    }
    await t.query("update step set status = 'done', lease_token = null, lease_until = null where id = $1", [c.id]);
    const next = await out.store(t);
    await enqueue(t, next);
    await t.query("update ledger set outcome = 'done', ended_at = clock_timestamp(), tokens_in = $2, tokens_out = $3 where id = $1", [c.ledger, out.tokens.in, out.tokens.out]);
    if (asksWriter(c.name)) await t.query("update night set refusals = 0, ask_again_at = null where id = 1 and refusals > 0");
    return true;
  });
}

/** Puts a step back after a refusal or an answer that could not be used. */
export async function release(db: Db, c: Claimed, outcome: "refused" | "failed") {
  await tx(db, async (t) => {
    const mine = await t.query("update step set status = 'ready', lease_token = null, lease_until = null, not_before = greatest(not_before, night_clock() + interval '2 minutes') where id = $1 and lease_token = $2 returning id", [c.id, c.token]);
    await t.query("update ledger set outcome = $2, ended_at = clock_timestamp() where id = $1 and outcome is null", [c.ledger, mine.rowCount ? outcome : "lost"]);
    if (outcome !== "refused" || !mine.rowCount) return;
    await t.query(`update night set refusals = refusals + 1,
      ask_again_at = case when refusals + 1 >= ${REFUSALS_BEFORE_PAUSE} then night_clock() + interval '${PAUSE_MINUTES} minutes' end where id = 1`);
  });
}
