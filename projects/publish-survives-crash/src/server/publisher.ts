import { fork, type ChildProcess } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Client, Connection, WorkflowNotFoundError } from '@temporalio/client';
import type { Done } from '../worker/activities.js';

export const RESTART_MS = Number(process.env.RESTART_MS ?? 4000);
export const MAX_PUBLISHING = 3;
const WORKER = fileURLToPath(new URL('../worker/worker.js', import.meta.url));
const STEPS = ['build', 'changeDatabase', 'startPreview', 'checkPreview', 'switchVisitors'] as const;

export type Step = {
  id: (typeof STEPS)[number];
  state: 'todo' | 'waiting' | 'running' | 'retrying' | 'done' | 'failed';
  attempt: number;
  note: string | null;
  goneAt: number | null;
  backAt: number | null;
  effectDone?: boolean;
};
export type Run = {
  runId: string;
  result: 'running' | 'published' | 'rejected' | 'failed';
  steps: Step[];
  events: number;
};
type Job = { runId: string; child: ChildProcess | null; downSince: number | null; restart?: NodeJS.Timeout; kills: number; finished: boolean };

const jobs = new Map<string, Job>();
let client: Client;

export async function connect() {
  const connection = await Connection.connect({ address: process.env.TEMPORAL_ADDRESS ?? '127.0.0.1:7233' });
  client = new Client({ connection });
}

export const publishing = () => [...jobs.values()].filter((j) => !j.finished).length;
export const job = (visitor: string) => jobs.get(visitor);
export const workerDown = (visitor: string) => {
  const j = jobs.get(visitor);
  return !!j && !j.finished && !!j.downSince;
};

function spawnWorker(visitor: string, j: Job) {
  const child = fork(WORKER, [`publish-${visitor}`], { execArgv: ['--max-old-space-size=96'] });
  j.child = child;
  child.once('message', () => (j.downSince = null));
  child.once('exit', () => {
    if (j.child !== child) return;
    j.child = null;
    if (j.finished) return;
    j.downSince ??= Date.now();
    j.restart = setTimeout(() => spawnWorker(visitor, j), RESTART_MS);
  });
}

export async function start(visitor: string, run: number): Promise<boolean> {
  const old = jobs.get(visitor);
  if (old && !old.finished) return true;
  if (publishing() >= MAX_PUBLISHING) return false;
  const runId = `publish-${visitor}-${run}`;
  const j: Job = { runId, child: null, downSince: null, kills: 0, finished: false };
  jobs.set(visitor, j);
  try {
    await client.workflow.start('publish', { workflowId: runId, taskQueue: `publish-${visitor}`, args: [{ visitor, runId }], workflowExecutionTimeout: '5m' });
  } catch (e) {
    jobs.delete(visitor);
    throw e;
  }
  spawnWorker(visitor, j);
  void client.workflow.getHandle(runId).result().catch(() => {}).finally(() => stopWorker(j));
  return true;
}

function stopWorker(j: Job) {
  j.finished = true;
  clearTimeout(j.restart);
  j.child?.kill('SIGKILL');
  j.child = null;
}

export function kill(visitor: string): number | null {
  const j = jobs.get(visitor);
  if (!j || j.finished || !j.child?.pid || j.downSince) return null;
  const pid = j.child.pid;
  j.downSince = Date.now();
  j.kills++;
  j.child.kill('SIGKILL');
  return pid;
}

export async function forget(visitor: string) {
  const j = jobs.get(visitor);
  if (!j) return;
  if (!j.finished) await client.workflow.getHandle(j.runId).terminate('visitor removed').catch(() => {});
  stopWorker(j);
  jobs.delete(visitor);
}

export async function deleteHistory(workflowId: string) {
  await client.connection.workflowService.deleteWorkflowExecution({ namespace: 'default', workflowExecution: { workflowId } }).catch(() => {});
}

const ms = (t?: { seconds?: unknown; nanos?: number | null } | null) => (t ? Number(t.seconds) * 1000 + Math.floor((t.nanos ?? 0) / 1e6) : null);
const decode = <T>(p?: { data?: Uint8Array | null } | null): T | null => (p?.data ? (JSON.parse(Buffer.from(p.data).toString()) as T) : null);

// Everything shown about the steps comes from Temporal: its event history, and, for the step
// that is running now, its pending-activity record.
export async function readRun(runId: string): Promise<Run | null> {
  const handle = client.workflow.getHandle(runId);
  let history, described;
  try {
    [history, described] = await Promise.all([handle.fetchHistory(), handle.describe()]);
  } catch (e) {
    if (e instanceof WorkflowNotFoundError) return null;
    throw e;
  }
  const steps: Step[] = STEPS.map((id) => ({ id, state: 'todo', attempt: 0, note: null, goneAt: null, backAt: null }));
  const scheduled = new Map<string, Step>();
  let result: Run['result'] = 'running';
  for (const ev of history.events ?? []) {
    const s = ev.activityTaskScheduledEventAttributes;
    if (s) {
      const step = steps.find((x) => x.id === s.activityType?.name)!;
      step.state = 'waiting';
      scheduled.set(String(ev.eventId), step);
    }
    const started = ev.activityTaskStartedEventAttributes;
    if (started) {
      const step = scheduled.get(String(started.scheduledEventId))!;
      step.attempt = started.attempt ?? 1;
      step.backAt = step.attempt > 1 ? ms(ev.eventTime) : null;
    }
    const done = ev.activityTaskCompletedEventAttributes;
    if (done) {
      const step = scheduled.get(String(done.scheduledEventId))!;
      const out = decode<Done>(done.result?.payloads?.[0]);
      step.state = out?.passed === false ? 'failed' : 'done';
      step.note = out?.note ?? null;
      step.goneAt = out?.lastSeenBeforeRetry ?? null;
    }
    const failed = ev.activityTaskFailedEventAttributes ?? ev.activityTaskTimedOutEventAttributes;
    if (failed) {
      const step = scheduled.get(String(failed.scheduledEventId))!;
      step.state = 'failed';
      step.note = failed.failure?.message ?? null;
    }
    const end = ev.workflowExecutionCompletedEventAttributes;
    if (end) result = decode<'published' | 'rejected'>(end.result?.payloads?.[0]) ?? 'failed';
    if (ev.workflowExecutionFailedEventAttributes || ev.workflowExecutionTerminatedEventAttributes) result = 'failed';
  }
  for (const p of described.raw.pendingActivities ?? []) {
    const step = steps.find((x) => x.id === p.activityType?.name);
    if (!step || step.state !== 'waiting') continue;
    const beat = decode<{ at: number; effectDone: boolean; before: number | null }>(p.heartbeatDetails?.payloads?.[0]);
    step.attempt = p.attempt ?? 1;
    step.effectDone = !!beat?.effectDone;
    step.goneAt = step.attempt > 1 ? (beat?.before ?? beat?.at ?? null) : null;
    const startedNow = p.state === 2; // PENDING_ACTIVITY_STATE_STARTED
    step.backAt = step.attempt > 1 && startedNow ? ms(p.lastStartedTime) : null;
    step.state = startedNow ? 'running' : step.attempt > 1 ? 'retrying' : 'waiting';
  }
  return { runId, result, steps, events: history.events?.length ?? 0 };
}
