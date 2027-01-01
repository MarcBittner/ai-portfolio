import { Queue, UnrecoverableError, Worker, type Job } from 'bullmq';
import { Redis } from 'ioredis';
import type { Mapping } from '../mappings/index.js';
import { Unreadable, type Canonical } from '../match/types.js';
import { trace, type Db } from './db.js';

export interface JobData { ws: string; source: string; messageId: string }

export const TRIES = 8;
export const FIRST_DELAY_MS = Number(process.env.FIRST_DELAY_MS ?? 1000);
export const delayAfter = (attemptsMade: number) => FIRST_DELAY_MS * 2 ** Math.max(0, attemptsMade - 1);

export const redisFor = (url: string) => new Redis(url, { maxRetriesPerRequest: null });

export const openQueue = (name: string, connection: Redis) =>
  new Queue<JobData>(name, {
    connection,
    defaultJobOptions: { attempts: TRIES, backoff: { type: 'exponential', delay: FIRST_DELAY_MS }, removeOnComplete: true },
  });

export interface WorkerOptions {
  name: string; connection: Redis; db: Db; mappings: Map<string, Mapping>; chartUrl: string;
  lockMs?: number; pause?: 'before' | 'after';
}

export function startWorker(o: WorkerOptions) {
  const stopHere = (point: string) => {
    if (o.pause !== point) return;
    console.log('paused');
    return new Promise<never>(() => {});
  };

  async function run(job: Job<JobData>) {
    const { ws, source, messageId } = job.data;
    const row = (await o.db.query('select raw from message where ws=$1 and source=$2 and message_id=$3', [ws, source, messageId])).rows[0];
    if (!row) return;
    await trace(o.db, ws, source, messageId, `picked up by the worker, try ${job.attemptsStarted} of ${TRIES}`);
    let message: Canonical;
    try {
      message = o.mappings.get(source)!.read(row.raw);
    } catch (error) {
      if (!(error instanceof Unreadable)) throw error;
      await o.db.query('update message set stopped_reason=$4 where ws=$1 and source=$2 and message_id=$3', [ws, source, messageId, error.message]);
      throw new UnrecoverableError(error.message);
    }
    await o.db.query('update message set kind=$4, subject=$5 where ws=$1 and source=$2 and message_id=$3',
      [ws, source, messageId, message.kind, message.kind === 'patient' ? message.patient.localId : message.visit.visitId]);
    await stopHere('before');
    const answer = await fetch(`${o.chartUrl}/file`, {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ws, message }), signal: AbortSignal.timeout(10_000),
    });
    if (!answer.ok) throw new Error(`Chart service answered ${answer.status}`);
    await stopHere('after');
    await o.db.query('update message set stopped_reason=null where ws=$1 and source=$2 and message_id=$3', [ws, source, messageId]);
  }

  const lock = o.lockMs ?? 30_000;
  const worker = new Worker<JobData>(o.name, run, { connection: o.connection, concurrency: 1, lockDuration: lock, stalledInterval: lock, maxStalledCount: 3 });
  worker.on('failed', (job, error) => {
    if (!job) return;
    const { ws, source, messageId } = job.data;
    const again = !(error instanceof UnrecoverableError) && job.attemptsMade < TRIES;
    const line = again
      ? `failed: ${error.message}. Next try in ${delayAfter(job.attemptsMade) / 1000} s`
      : `stopped: ${error.message}`;
    void (async () => {
      if (!again) await o.db.query('update message set stopped_reason=$4 where ws=$1 and source=$2 and message_id=$3', [ws, source, messageId, error.message]);
      await trace(o.db, ws, source, messageId, line);
    })().catch((e) => console.error(e.message));
  });
  worker.on('error', (error) => console.error(error.message));
  return worker;
}
