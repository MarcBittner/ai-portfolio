import type pg from "pg";
import { transaction, type Q } from "./db.ts";

export const STEPS = ["review", "identity", "contract", "payout", "access", "active"] as const;
export type Step = (typeof STEPS)[number];
export const MAX_ATTEMPTS = 3;

export class Problem extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export type Expert = {
  id: number; project_id: number; name: string; legal_name: string; id_document_name: string;
  step: Step; state: string; problem: string | null; attempts: number; version: number;
  signed: boolean; lose_reply: boolean;
};

class Transient extends Error {}
class Permanent extends Error {}

export const nextStep = (s: Step): Step => STEPS[Math.min(STEPS.indexOf(s) + 1, STEPS.length - 1)]!;

export const backoffMs = (attempt: number, base: number) => base * 2 ** (attempt - 1);

export const log = (db: Q, expertId: number | null, actor: string, message: string) =>
  db.query("insert into events (expert_id, actor, message) values ($1,$2,$3)", [expertId, actor, message]);

// Stands in for the outside vendors. Like a real one, it keys each request, so a repeat returns the first record.
// It writes on its own connection: the vendor keeps what it did even when our side never hears back.
async function callVendor(pool: pg.Pool, e: Expert): Promise<{ reference: string; repeated: boolean }> {
  if (e.step === "identity" && e.legal_name.trim().toLowerCase() !== e.id_document_name.trim().toLowerCase())
    throw new Permanent("Identity check: the name on the profile does not match the ID document");
  if (e.step === "payout") {
    const up = (await pool.query("select up from services where name = 'payments'")).rows[0]?.up;
    if (!up) throw new Transient("Payments service timed out");
  }
  const prefix = { identity: "IDV", contract: "DOC", payout: "PAY", access: "WSP" }[e.step as "identity"];
  const r = await pool.query<{ reference: string; requests: number }>(
    `insert into vendor_records (idempotency_key, step, expert_id, reference) values ($1,$2,$3,$4)
     on conflict (idempotency_key) do update set requests = vendor_records.requests + 1
     returning reference, requests`,
    [`${e.step}:${e.id}`, e.step, e.id, `${prefix}-${e.id}`],
  );
  return { reference: r.rows[0]!.reference, repeated: r.rows[0]!.requests > 1 };
}

async function runOne(pool: pg.Pool, baseMs: number): Promise<boolean> {
  return transaction(pool, async (tx) => {
    const e = (
      await tx.query<Expert>(
        `select * from experts where state = 'queued' and run_after <= now()
         order by run_after, id limit 1 for no key update skip locked`,
      )
    ).rows[0];
    if (!e) return false;

    if (e.step === "contract" && !e.signed) {
      await tx.query("update experts set state = 'waiting', problem = $2, version = version + 1 where id = $1", [e.id, "Waiting for the expert to sign the contract"]);
      await log(tx, e.id, "workflow", "Contract sent for signature");
      return true;
    }

    const attempt = e.attempts + 1;
    try {
      const { reference, repeated } = await callVendor(pool, e);
      if (e.lose_reply) {
        await tx.query("update experts set lose_reply = false where id = $1", [e.id]);
        throw new Transient("E-signature service created the contract but the reply was lost");
      }
      const step = nextStep(e.step);
      await tx.query(
        `update experts set step = $2, state = $3, problem = null, attempts = 0, run_after = now(), step_since = now(), version = version + 1 where id = $1`,
        [e.id, step, step === "active" ? "active" : "queued"],
      );
      await log(tx, e.id, "workflow", repeated
        ? `${e.step} done: vendor returned the existing record ${reference}, nothing was created twice`
        : `${e.step} done: ${reference}`);
      if (step === "active") await log(tx, e.id, "workflow", "Expert is active on the project");
    } catch (err) {
      if (!(err instanceof Transient || err instanceof Permanent)) throw err;
      const final = err instanceof Permanent || attempt >= MAX_ATTEMPTS;
      const problem = err instanceof Permanent ? err.message : final ? `${err.message} after ${attempt} tries` : `${err.message}. Retrying`;
      await tx.query(
        `update experts set state = $2, problem = $3, attempts = $4, run_after = now() + make_interval(secs => $5), version = version + 1 where id = $1`,
        [e.id, final ? "failed" : "queued", problem, attempt, final ? 0 : backoffMs(attempt, baseMs) / 1000],
      );
      await log(tx, e.id, "workflow", `${e.step} try ${attempt}: ${err.message}`);
    }
    return true;
  });
}

export async function runDue(pool: pg.Pool, baseMs = 2000): Promise<number> {
  let n = 0;
  while (n < 100 && (await runOne(pool, baseMs))) n++;
  return n;
}

async function change(pool: pg.Pool, id: number, version: number, fn: (tx: Q, e: Expert) => Promise<void>): Promise<void> {
  await transaction(pool, async (tx) => {
    const e = (await tx.query<Expert>("select * from experts where id = $1 for no key update", [id])).rows[0];
    if (!e) throw new Problem(404, "No such expert");
    if (e.version !== version) throw new Problem(409, `${e.name} changed since you loaded the page. Look again, then retry.`);
    await fn(tx, e);
  });
}

const requeue = (tx: Q, id: number) =>
  tx.query("update experts set state = 'queued', problem = null, attempts = 0, run_after = now(), version = version + 1 where id = $1", [id]);

export const retry = (pool: pg.Pool, id: number, version: number) =>
  change(pool, id, version, async (tx, e) => {
    if (e.state !== "failed") throw new Problem(409, `${e.name} has no failed step to retry`);
    await requeue(tx, id);
    await log(tx, id, "operator", `Retried ${e.step}`);
  });

export const fixName = (pool: pg.Pool, id: number, version: number, legalName: string) =>
  change(pool, id, version, async (tx, e) => {
    if (e.step !== "identity" || e.state !== "failed") throw new Problem(409, "The name can only be corrected while the identity check is failing");
    const name = legalName.trim();
    if (name.length < 2 || name.length > 80) throw new Problem(422, "Enter a legal name of 2 to 80 characters");
    await tx.query("update experts set legal_name = $2 where id = $1", [id, name]);
    await requeue(tx, id);
    await log(tx, id, "operator", `Changed legal name from "${e.legal_name}" to "${name}" and retried`);
  });

export const review = (pool: pg.Pool, id: number, version: number, decision: string, note: string) =>
  change(pool, id, version, async (tx, e) => {
    if (e.state !== "review") throw new Problem(409, `${e.name} is not waiting for review`);
    if (decision !== "approve" && decision !== "reject") throw new Problem(422, "Decision must be approve or reject");
    const why = note.trim().slice(0, 300);
    if (why.length < 5) throw new Problem(422, "Write a short reason, so the score can be audited later");
    if (decision === "approve")
      await tx.query("update experts set step = 'identity', state = 'queued', problem = null, run_after = now(), step_since = now(), version = version + 1 where id = $1", [id]);
    else await tx.query("update experts set state = 'rejected', problem = null, version = version + 1 where id = $1", [id]);
    await log(tx, id, "operator", `${decision === "approve" ? "Approved" : "Rejected"} after review: ${why}`);
  });

export const sign = (pool: pg.Pool, id: number, version: number) =>
  change(pool, id, version, async (tx, e) => {
    if (e.state !== "waiting") throw new Problem(409, `${e.name} has no contract waiting for signature`);
    await tx.query("update experts set signed = true where id = $1", [id]);
    await requeue(tx, id);
    await log(tx, id, "expert", "Signed the contract");
  });

export const remind = (pool: pg.Pool, id: number, version: number) =>
  change(pool, id, version, async (tx, e) => {
    if (e.state !== "waiting") throw new Problem(409, `${e.name} has nothing to be reminded about`);
    const recent = await tx.query("select 1 from events where expert_id = $1 and message = 'Reminder sent' and at > now() - interval '24 hours'", [id]);
    if (recent.rowCount) throw new Problem(409, `${e.name} was already reminded in the last 24 hours`);
    await log(tx, id, "operator", "Reminder sent");
  });

export async function retryStep(pool: pg.Pool, step: string): Promise<number> {
  return transaction(pool, async (tx) => {
    const r = await tx.query<{ id: number }>("select id from experts where state = 'failed' and step = $1 for no key update", [step]);
    for (const { id } of r.rows) {
      await requeue(tx, id);
      await log(tx, id, "operator", `Retried ${step} with all others at this step`);
    }
    return r.rows.length;
  });
}

export async function setPayments(pool: pg.Pool, up: boolean): Promise<void> {
  await pool.query("update services set up = $1 where name = 'payments'", [up]);
  await log(pool, null, "operator", `Payments service marked ${up ? "up" : "down"} (simulated)`);
}

export async function board(db: Q) {
  const projects = (
    await db.query(
      `select p.id, p.name, p.field, p.seats, to_char(p.due,'YYYY-MM-DD') as due,
              (p.due - current_date)::int as days_left,
              count(e.id) filter (where e.state = 'active')::int as active,
              count(e.id) filter (where e.state not in ('active','rejected'))::int as in_progress
       from projects p left join experts e on e.project_id = p.id
       group by p.id order by p.due, p.id`,
    )
  ).rows;
  const experts = (
    await db.query(
      `select e.id, e.project_id, e.name, e.legal_name, e.id_document_name, e.country, e.score, e.rubric, e.step, e.state, e.problem, e.version,
              floor(extract(epoch from now() - e.step_since) / 3600)::int as hours_in_step
       from experts e join projects p on p.id = e.project_id
       order by case e.state when 'failed' then 0 when 'review' then 1 when 'waiting' then 2 when 'queued' then 3 else 4 end, p.due, e.step_since, e.id`,
    )
  ).rows;
  const payments = (await db.query("select up from services where name = 'payments'")).rows[0]?.up === true;
  return { projects, experts, payments_up: payments };
}

export async function history(db: Q, id: number) {
  const events = (await db.query("select at, actor, message from events where expert_id = $1 order by id desc limit 30", [id])).rows;
  const records = (await db.query("select step, reference, requests from vendor_records where expert_id = $1 order by created_at", [id])).rows;
  return { events, records };
}
