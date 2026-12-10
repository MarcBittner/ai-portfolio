import type { Check, PrismaClient } from "@prisma/client";
import { backoffMs, MAX_ATTEMPTS, reviewReasons } from "./domain.js";
import { callPayer, PayerError, VISITS, WorkerCrash } from "./payer.js";

export type QueueOptions = { leaseMs: number; baseBackoffMs: number };

const defaults: QueueOptions = { leaseMs: 5000, baseBackoffMs: 1000 };

/** Idempotent: the unique (batch, visitRef) key makes a replayed file a no-op. */
export async function enqueue(db: PrismaClient, batch: string) {
  const { count } = await db.check.createMany({
    data: VISITS.map((v) => ({
      batch,
      visitRef: v.ref,
      patient: v.patient,
      payer: v.payer,
      visitAt: new Date(Date.now() + v.hoursAway * 3_600_000),
    })),
    skipDuplicates: true,
  });
  return { created: count, duplicates: VISITS.length - count };
}

/** One job per call, soonest visit first. SKIP LOCKED lets any number of workers pull without colliding. */
export async function claim(db: PrismaClient, worker: string, opts = defaults): Promise<Check | null> {
  const now = new Date();
  const lease = new Date(now.getTime() + opts.leaseMs);
  const rows = await db.$queryRaw<{ id: number }[]>`
    UPDATE "Check" SET status = 'RUNNING', attempts = attempts + 1, worker = ${worker}, "leaseUntil" = ${lease}
    WHERE id = (
      SELECT id FROM "Check"
      WHERE (status IN ('QUEUED', 'RETRY_WAIT') AND "runAt" <= ${now})
         OR (status = 'RUNNING' AND "leaseUntil" < ${now})
      ORDER BY "visitAt"
      FOR UPDATE SKIP LOCKED
      LIMIT 1
    )
    RETURNING id`;
  return rows.length ? db.check.findUnique({ where: { id: rows[0].id } }) : null;
}

type Outcome = { status: string; reasons?: string[]; response?: object; runAt?: Date; detail: string };

/** Fenced write: a worker that lost its lease no longer matches the attempt number and changes nothing. */
export async function settle(db: PrismaClient, job: Check, outcome: Outcome): Promise<boolean> {
  const { detail, ...data } = outcome;
  return db.$transaction(async (tx) => {
    const { count } = await tx.check.updateMany({
      where: { id: job.id, status: "RUNNING", attempts: job.attempts, round: job.round },
      data: { ...data, leaseUntil: null },
    });
    if (count) await tx.event.create({ data: { checkId: job.id, actor: job.worker ?? "worker", detail } });
    return count === 1;
  });
}

export async function process(db: PrismaClient, job: Check, opts = defaults): Promise<void> {
  if (job.attempts > MAX_ATTEMPTS) {
    await settle(db, job, { status: "NEEDS_REVIEW", reasons: ["Gave up: the check never finished"], detail: "Moved to review" });
    return;
  }
  try {
    const response = callPayer(job.visitRef, job.attempts, job.round);
    const reasons = reviewReasons(response);
    await settle(db, job, {
      status: reasons.length ? "NEEDS_REVIEW" : "VERIFIED",
      reasons,
      response,
      detail: reasons.length ? `Attempt ${job.attempts}: sent to review. ${reasons.join(". ")}` : `Attempt ${job.attempts}: verified`,
    });
  } catch (err) {
    if (err instanceof WorkerCrash) {
      await db.event.create({
        data: { checkId: job.id, actor: job.worker ?? "worker", detail: `Attempt ${job.attempts}: worker died mid-check; waiting for its lease to expire` },
      });
      return;
    }
    if (!(err instanceof PayerError)) throw err;
    if (err.retryable && job.attempts < MAX_ATTEMPTS) {
      const wait = backoffMs(job.attempts, err.retryAfterMs, Math.random, opts.baseBackoffMs);
      await settle(db, job, {
        status: "RETRY_WAIT",
        runAt: new Date(Date.now() + wait),
        detail: `Attempt ${job.attempts}: ${err.message}. Retry in ${(wait / 1000).toFixed(1)} s`,
      });
    } else {
      const why = err.retryable ? `${err.message} on all ${MAX_ATTEMPTS} attempts` : `${err.message}; retrying cannot fix it`;
      await settle(db, job, { status: "NEEDS_REVIEW", reasons: [why], detail: `Attempt ${job.attempts}: ${why}` });
    }
  }
}

export const DECISIONS = {
  approve: "APPROVED",
  self_pay: "SELF_PAY",
  contact_patient: "OUTREACH",
  retry: "QUEUED",
} as const;

export type Decision = keyof typeof DECISIONS;

export async function decide(db: PrismaClient, batch: string, id: number, decision: Decision, note: string) {
  if (decision === "approve" && note.trim().length < 5) {
    return { ok: false as const, error: "Approving over a flag needs a note saying why." };
  }
  return db.$transaction(async (tx) => {
    const { count } = await tx.check.updateMany({
      where: { id, batch, status: "NEEDS_REVIEW" },
      data: decision === "retry"
        ? { status: "QUEUED", attempts: 0, round: { increment: 1 }, runAt: new Date(), reasons: [] }
        : { status: DECISIONS[decision] },
    });
    if (!count) return { ok: false as const, error: "This check is no longer waiting for review." };
    await tx.event.create({
      data: { checkId: id, actor: "reviewer", detail: `${decision.replace("_", " ")}${note.trim() ? `: ${note.trim()}` : ""}` },
    });
    return { ok: true as const };
  });
}

export function startWorkers(db: PrismaClient, n = 2, opts = defaults) {
  for (let i = 1; i <= n; i++) {
    const name = `worker-${i}`;
    const loop = async () => {
      let job: Check | null = null;
      try {
        job = await claim(db, name, opts);
        if (job) await process(db, job, opts);
      } catch (err) {
        console.error(name, err);
      }
      setTimeout(loop, job ? 700 : 400);
    };
    setTimeout(loop, i * 150);
  }
}
