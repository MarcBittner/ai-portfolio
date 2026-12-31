import { randomBytes, randomUUID } from 'node:crypto';
import { serve } from '@hono/node-server';
import { serveStatic } from '@hono/node-server/serve-static';
import { and, count, eq, lt, sql } from 'drizzle-orm';
import * as esbuild from 'esbuild';
import { Hono } from 'hono';
import { bodyLimit } from 'hono/body-limit';
import { V1, V2, V2_BROKEN } from '../apps/source.js';
import { DDL, ID, appSchema, db, migrations, pool, previews, switches, versions, visitors } from './db.js';
import * as publisher from './publisher.js';

const PORT = Number(process.env.PORT ?? 8080);
const LIFE_MS = Number(process.env.VISITOR_LIFE_MS ?? 15 * 60_000);
const MAX_VISITORS = 200;

type App = {
  columns: readonly string[];
  toRow(form: Record<string, unknown>): Record<string, string>;
  page(orders: unknown[]): string;
};
const loaded = new Map<string, Promise<App>>();
// Only our own two sources are ever built; nothing a visitor types is run.
function load(code: string): Promise<App> {
  let app = loaded.get(code);
  if (!app) loaded.set(code, (app = import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)));
  return app;
}

const { code: SEED } = await esbuild.transform(V1, { loader: 'ts', format: 'esm', minify: true });
await esbuild.stop();

async function createVisitor(): Promise<string | null> {
  const [{ n }] = await db.select({ n: count() }).from(visitors);
  if (n >= MAX_VISITORS) return null;
  const id = randomBytes(8).toString('hex');
  const schema = appSchema(id);
  await db.transaction(async (tx) => {
    await tx.insert(visitors).values({ id });
    await tx.insert(versions).values([
      { visitor: id, number: 1, source: V1, hash: 'seed', bundle: SEED },
      { visitor: id, number: 2, source: V2 },
    ]);
    await tx.execute(sql.raw(`create schema ${schema};
      create table ${schema}.orders (n serial, id text primary key, customer text not null, bread text not null, created_at timestamptz not null default now());
      insert into ${schema}.orders (id, customer, bread) values ('a', 'Noor', 'Sourdough'), ('b', 'Sam', 'Rye')`));
  });
  return id;
}

async function removeVisitor(id: string) {
  const [v] = await db.select().from(visitors).where(eq(visitors.id, id));
  if (!v) return;
  await publisher.forget(id);
  for (let run = 1; run <= v.run; run++) await publisher.deleteHistory(`publish-${id}-${run}`);
  await db.transaction(async (tx) => {
    await tx.execute(sql.raw(`drop schema if exists ${appSchema(id)} cascade`));
    for (const t of [versions, migrations, previews, switches] as const) await tx.delete(t).where(eq(t.visitor, id));
    await tx.delete(visitors).where(eq(visitors.id, id));
  });
}

async function sweep() {
  const old = await db.select({ id: visitors.id }).from(visitors).where(lt(visitors.createdAt, new Date(Date.now() - LIFE_MS)));
  for (const v of old) await removeVisitor(v.id);
}

async function visitorState(id: string) {
  const [v] = await db.select().from(visitors).where(eq(visitors.id, id));
  if (!v) return null;
  const run = v.run ? await publisher.readRun(`publish-${id}-${v.run}`) : null;
  const [built] = await db.select({ hash: versions.hash }).from(versions).where(and(eq(versions.visitor, id), eq(versions.number, 2)));
  const [m] = await db.select({ n: count() }).from(migrations).where(eq(migrations.visitor, id));
  const [s] = await db.select({ n: count() }).from(switches).where(eq(switches.visitor, id));
  const orders = await db.execute(sql.raw(`select count(*)::int as n from ${appSchema(id)}.orders`));
  return {
    id,
    live: v.liveVersion,
    broken: v.broken,
    run,
    serverDown: publisher.workerDown(id),
    counts: { bundle: built?.hash ?? null, migrations: m.n, switches: s.n, orders: Number(orders.rows[0].n) },
  };
}

const app = new Hono();
app.use('*', bodyLimit({ maxSize: 4096 }));
app.use('*', async (c, next) => {
  await next();
  c.header('X-Content-Type-Options', 'nosniff');
  c.header('Referrer-Policy', 'no-referrer');
});
app.get('/health', (c) => c.json({ ok: true }));

app.post('/api/visit', async (c) => {
  const { id } = await c.req.json<{ id?: string }>().catch(() => ({ id: undefined }));
  if (id && ID.test(id)) {
    const state = await visitorState(id);
    if (state) return c.json(state);
  }
  const made = await createVisitor();
  return made ? c.json(await visitorState(made)) : c.json({ error: 'Too many visitors right now. Please try again in a few minutes.' }, 503);
});

const known = async (id: string) => (ID.test(id) ? (await db.select().from(visitors).where(eq(visitors.id, id)))[0] : undefined);

app.get('/api/v/:id', async (c) => {
  const state = (await known(c.req.param('id'))) && (await visitorState(c.req.param('id')));
  return state ? c.json(state) : c.json({ error: 'gone' }, 404);
});

let starting = Promise.resolve();
app.post('/api/v/:id/publish', async (c) => {
  const id = c.req.param('id');
  const { broken = false } = await c.req.json<{ broken?: boolean }>().catch(() => ({ broken: false }));
  // One start at a time, so the limit of three cannot be passed by two clicks at once.
  const turn = starting.then(async () => {
    const v = await known(id);
    if (!v) return 404;
    if (v.run) return 409;
    if (publisher.publishing() >= publisher.MAX_PUBLISHING) return 429;
    await db.update(versions).set({ source: broken ? V2_BROKEN : V2 }).where(and(eq(versions.visitor, id), eq(versions.number, 2)));
    if (!(await publisher.start(id, 1))) return 429;
    await db.update(visitors).set({ run: 1, broken: !!broken }).where(eq(visitors.id, id));
    return 202;
  });
  starting = turn.then(() => {}, () => {});
  const status = await turn;
  return c.json(status === 429 ? { waiting: true, limit: publisher.MAX_PUBLISHING } : {}, status);
});

app.post('/api/v/:id/stop', async (c) => {
  const id = c.req.param('id');
  const pid = (await known(id)) ? publisher.kill(id) : null;
  if (pid) console.log(`stop: SIGKILL to worker ${pid} of ${id}`);
  return pid ? c.json({ killed: true }) : c.json({ killed: false }, 409);
});

app.post('/api/v/:id/reset', async (c) => {
  if (await known(c.req.param('id'))) await removeVisitor(c.req.param('id'));
  return c.json({});
});

async function liveApp(id: string, which: 'app' | 'preview') {
  const v = await known(id);
  if (!v) return null;
  const number = which === 'app' ? v.liveVersion : 2;
  const [row] = await db.select().from(versions).where(and(eq(versions.visitor, id), eq(versions.number, number)));
  return row?.bundle ? load(row.bundle) : null;
}

const NOT_THERE = '<!doctype html><meta charset="utf-8"><p style="font:14px system-ui">This page is not there any more. Reload the demo.</p>';

for (const which of ['app', 'preview'] as const) {
  app.get(`/v/:id/${which}/`, async (c) => {
    const code = await liveApp(c.req.param('id'), which);
    if (!code) return c.html(NOT_THERE, 404);
    const orders = await db.execute(sql.raw(`select * from ${appSchema(c.req.param('id'))}.orders order by n desc limit 4`));
    c.header('Cache-Control', 'no-store');
    return c.html(code.page(orders.rows));
  });
  app.post(`/v/:id/${which}/order`, async (c) => {
    const id = c.req.param('id');
    const code = await liveApp(id, which);
    if (!code) return c.html(NOT_THERE, 404);
    const json = c.req.header('content-type')?.includes('application/json');
    const form = (json ? await c.req.json() : await c.req.parseBody()) as Record<string, unknown>;
    let saved;
    try {
      const row = code.toRow(form);
      const orderId = which === 'preview' && typeof form.id === 'string' ? form.id : randomUUID();
      const cols = code.columns;
      const table = sql.raw(`${appSchema(id)}.orders`);
      const res = await db.execute(sql`insert into ${table} (id, ${sql.raw(cols.join(', '))})
        values (${orderId}, ${sql.join(cols.map((k) => sql`${row[k]}`), sql`, `)})
        on conflict (id) do update set customer = excluded.customer returning *`);
      saved = res.rows[0];
      await db.execute(sql`delete from ${table} where n not in (select n from ${table} order by n desc limit 20)`);
    } catch (e) {
      const message = e instanceof Error ? e.message : String(e);
      return c.json({ error: message.slice(0, 120) }, 500);
    }
    return json ? c.json({ saved }) : c.redirect('./', 303);
  });
}

app.use('/*', serveStatic({ root: './dist/web' }));
app.onError((e, c) => {
  console.error(e);
  return c.json({ error: 'something went wrong here' }, 500);
});

await pool.query(DDL);
await publisher.connect();
// A restart of this process ends every publishing run, so what is left of earlier visitors is removed.
for (const v of await db.select({ id: visitors.id }).from(visitors)) await removeVisitor(v.id);
setInterval(() => sweep().catch((e) => console.error(e)), 30_000);
serve({ fetch: app.fetch, port: PORT }, () => console.log(`listening on ${PORT}`));
