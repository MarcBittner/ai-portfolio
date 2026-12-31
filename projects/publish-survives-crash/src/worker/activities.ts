import { createHash } from 'node:crypto';
import { Context } from '@temporalio/activity';
import { and, eq, sql } from 'drizzle-orm';
import * as esbuild from 'esbuild';
import { appSchema, db, migrations, previews, switches, versions, visitors } from '../server/db.js';
import type { Input } from './workflow.js';

const STEP_MS = Number(process.env.STEP_MS ?? 3000);
const APP = `http://127.0.0.1:${process.env.PORT ?? 8080}`;

export type Done = { note: string; lastSeenBeforeRetry: number | null; passed?: boolean };
type Beat = { at: number; effectDone: boolean; before: number | null };

// The pauses are there so a person can press Stop; the heartbeats tell Temporal the worker is alive.
async function step(work: () => Promise<{ note: string; passed?: boolean }>): Promise<Done> {
  const ctx = Context.current();
  const last = ctx.info.heartbeatDetails as Beat | undefined;
  const before = ctx.info.attempt > 1 ? (last?.at ?? null) : null;
  let effectDone = false;
  const beat = () => ctx.heartbeat({ at: Date.now(), effectDone, before } satisfies Beat);
  const wait = async (ms: number) => {
    for (const end = Date.now() + ms; Date.now() < end; ) {
      beat();
      await ctx.sleep(Math.min(250, Math.max(1, end - Date.now())));
    }
  };
  await wait(STEP_MS / 3);
  const out = await work();
  effectDone = true;
  await wait((STEP_MS * 2) / 3);
  return { ...out, lastSeenBeforeRetry: before };
}

const version2 = (visitor: string) => and(eq(versions.visitor, visitor), eq(versions.number, 2));
async function built(visitor: string) {
  const [v] = await db.select().from(versions).where(version2(visitor));
  if (!v?.hash) throw new Error('version 2 is not built');
  return v as typeof v & { hash: string };
}

export async function build({ visitor }: Input): Promise<Done> {
  return step(async () => {
    const [v] = await db.select().from(versions).where(version2(visitor));
    if (!v) throw new Error('no version 2 source');
    const { code } = await esbuild.transform(v.source, { loader: 'ts', format: 'esm', minify: true });
    await esbuild.stop();
    const hash = createHash('sha256').update(code).digest('hex').slice(0, 12);
    await db.update(versions).set({ hash, bundle: code }).where(version2(visitor));
    return { note: `bundle ${hash}` };
  });
}

export async function changeDatabase({ visitor }: Input): Promise<Done> {
  return step(async () => {
    const added = await db.transaction(async (tx) => {
      const first = await tx.insert(migrations).values({ visitor, name: 'add-pickup-time' }).onConflictDoNothing().returning();
      await tx.execute(sql.raw(`alter table ${appSchema(visitor)}.orders add column if not exists pickup_time text`));
      return first.length > 0;
    });
    return { note: added ? 'column pickup_time added' : 'column pickup_time was already there' };
  });
}

export async function startPreview({ visitor }: Input): Promise<Done> {
  return step(async () => {
    const { hash } = await built(visitor);
    await db.insert(previews).values({ visitor, hash }).onConflictDoNothing();
    const res = await fetch(`${APP}/v/${visitor}/preview/`);
    const html = await res.text();
    if (!res.ok || !html.includes('version 2')) throw new Error(`preview answered ${res.status}`);
    return { note: 'version 2 answers at its own address' };
  });
}

export async function checkPreview({ visitor, runId }: Input): Promise<Done> {
  return step(async () => {
    const id = `check-${runId}`;
    const res = await fetch(`${APP}/v/${visitor}/preview/order`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ id, customer: 'Test order', bread: 'Rye', pickupTime: '07:45' }),
    });
    const body = (await res.json().catch(() => ({}))) as { saved?: { pickup_time?: string }; error?: string };
    const passed = res.ok && body.saved?.pickup_time === '07:45';
    await db.execute(sql`delete from ${sql.raw(appSchema(visitor))}.orders where id = ${id}`);
    return { passed, note: passed ? 'a test order was saved with its pick-up time' : `the test order failed: ${body.error ?? `HTTP ${res.status}`}` };
  });
}

export async function switchVisitors({ visitor, runId }: Input): Promise<Done> {
  return step(async () => {
    await db.transaction(async (tx) => {
      const first = await tx.insert(switches).values({ runId, visitor, toVersion: 2 }).onConflictDoNothing().returning();
      if (first.length) await tx.update(visitors).set({ liveVersion: 2 }).where(eq(visitors.id, visitor));
    });
    return { note: 'visitors now get version 2' };
  });
}
