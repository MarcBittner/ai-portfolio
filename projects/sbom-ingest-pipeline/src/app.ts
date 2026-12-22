import { readFile } from 'node:fs/promises';
import { setTimeout as sleep } from 'node:timers/promises';
import Fastify from 'fastify';
import { ObjectId } from 'mongodb';
import { ADVISORY, cycloneDx, makeDemo, PRODUCTS } from './demo.js';
import { isBefore, pathTo } from './sbom.js';
import { enqueue, QueueFull, replay, type Store } from './store.js';

const WEB: Record<string, [string, string]> = {
  '/': ['../../web/index.html', 'text/html; charset=utf-8'],
  '/style.css': ['../../web/style.css', 'text/css'],
  '/app.js': ['../web/app.js', 'text/javascript'],
};

export async function exposure(store: Store, component: string, fixedIn?: string) {
  const [hits, products] = await Promise.all([store.components.find({ name: component }).toArray(), store.products.find().toArray()]);
  const current = new Map(products.map((p) => [p._id, p]));
  return hits
    .flatMap((c) => {
      const p = current.get(c.product);
      if (!p || !p.jobId.equals(c.jobId) || (fixedIn && !isBefore(c.version, fixedIn))) return [];
      const path = pathTo(Object.fromEntries(p.edges), p.rootRef, c.ref);
      return [{ product: p._id, productVersion: p.version, component: c.name, version: c.version, supplier: c.supplier, synthetic: p.synthetic, path: path.map((r) => r.replace(/@[^@]*$/, '')) }];
    })
    .sort((a, b) => Number(a.synthetic) - Number(b.synthetic) || a.product.localeCompare(b.product));
}

const percentile = (values: number[], p: number): number => {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))]!;
};

export async function pipelineStats(store: Store) {
  const [counts, recent] = await Promise.all([
    store.jobs.aggregate<{ _id: string; n: number }>([{ $group: { _id: '$state', n: { $sum: 1 } } }]).toArray(),
    store.jobs.find({ state: 'done' }, { projection: { parseMs: 1, writeMs: 1 } }).sort({ finishedAt: -1 }).limit(200).toArray(),
  ]);
  const by = Object.fromEntries(counts.map((c) => [c._id, c.n]));
  return {
    queued: by.queued ?? 0,
    processing: by.processing ?? 0,
    done: by.done ?? 0,
    dead: by.dead ?? 0,
    queueLimit: store.options.queueLimit,
    parseP95: percentile(recent.map((r) => r.parseMs), 95),
    writeP50: percentile(recent.map((r) => r.writeMs), 50),
    writeP95: percentile(recent.map((r) => r.writeMs), 95),
  };
}

export function buildApp(store: Store) {
  const app = Fastify({ bodyLimit: 1024 * 1024 });
  const demo = makeDemo(store);
  let crafted = 0;

  app.removeContentTypeParser('application/json');
  app.addContentTypeParser('application/json', { parseAs: 'string' }, (_req, body, done) => done(null, body));

  app.setErrorHandler((err: Error & { statusCode?: number }, _req, reply) => {
    if (err instanceof QueueFull) return reply.code(429).header('retry-after', '2').send({ error: err.message });
    if (!err.statusCode || err.statusCode >= 500) console.error(err);
    return reply.code(err.statusCode ?? 500).send({ error: err.statusCode ? err.message : 'internal error' });
  });

  for (const [route, [file, type]] of Object.entries(WEB)) {
    app.get(route, async (_req, reply) => reply.type(type).send(await readFile(new URL(file, import.meta.url), 'utf8')));
  }

  app.get('/health', async () => {
    await store.db.command({ ping: 1 });
    return { ok: true };
  });

  app.post('/api/sboms', async (req, reply) => {
    if (typeof req.body !== 'string' || !req.body) return reply.code(400).send({ error: 'send a CycloneDX or SPDX JSON document' });
    const res = await enqueue(store, req.body);
    return reply.code(res.duplicate ? 200 : 202).send({ id: res.id.toHexString(), duplicate: res.duplicate });
  });

  app.get('/api/state', async () => {
    const [stats, products, advisories, jobs, models] = await Promise.all([
      pipelineStats(store),
      store.products.find({}, { projection: { edges: 0 } }).sort({ synthetic: 1, _id: 1 }).toArray(),
      store.advisories.find().sort({ publishedAt: -1 }).toArray(),
      store.jobs.find({ label: { $ne: 'load test' } }, { projection: { raw: 0 } }).sort({ _id: -1 }).limit(8).toArray(),
      store.components.find({ type: 'model' }).toArray(),
    ]);
    const exposed = await Promise.all(advisories.map(async (a) => ({ ...a, hits: await exposure(store, a.component, a.fixedIn) })));
    const current = new Set(products.map((p) => p.jobId.toHexString()));
    const run = demo.run;
    let load = null;
    if (run) {
      const [agg] = await store.jobs
        .aggregate<{ sboms: number; components: number; last: Date }>([
          { $match: { batch: run.batch, state: 'done' } },
          { $group: { _id: null, sboms: { $sum: 1 }, components: { $sum: '$components' }, last: { $max: '$finishedAt' } } },
        ])
        .toArray();
      const running = run.feeding || stats.queued + stats.processing > 0;
      const seconds = Math.max(0.001, ((running || !agg ? Date.now() : agg.last.getTime()) - run.startedAt) / 1000);
      load = { ...run, running, seconds, sboms: agg?.sboms ?? 0, components: agg?.components ?? 0 };
    }
    return {
      stats,
      load,
      products: products.map((p) => ({
        name: p._id,
        version: p.version,
        format: p.format,
        components: p.componentCount,
        synthetic: p.synthetic,
        advisories: exposed.filter((a) => a.hits.some((h) => h.product === p._id)).map((a) => ({ id: a._id, severity: a.severity })),
      })),
      advisories: exposed.map(({ hits, ...a }) => ({ ...a, affected: hits.length, hits: hits.slice(0, 6) })),
      models: models.filter((m) => current.has(m.jobId.toHexString())).map((m) => ({ product: m.product, name: m.name, version: m.version, supplier: m.supplier, license: m.license, weights: m.weights || 'not stated' })),
      jobs: jobs.map((j) => ({ id: j._id.toHexString(), label: j.label, state: j.state, attempts: j.attempts, history: j.history })),
    };
  });

  app.get<{ Querystring: { component?: string } }>('/api/exposure', async (req, reply) => {
    const component = req.query.component;
    if (typeof component !== 'string' || !component.trim()) return reply.code(400).send({ error: 'component is required' });
    const hits = await exposure(store, component.trim());
    return { component: component.trim(), affected: hits.length, hits: hits.slice(0, 50) };
  });

  app.get('/metrics', async (_req, reply) => {
    const s = await pipelineStats(store);
    const lines = [
      ...(['queued', 'processing', 'done', 'dead'] as const).map((k) => `sbom_jobs{state="${k}"} ${s[k]}`),
      `sbom_parse_ms{quantile="0.95"} ${s.parseP95.toFixed(2)}`,
      `sbom_write_ms{quantile="0.5"} ${s.writeP50.toFixed(2)}`,
      `sbom_write_ms{quantile="0.95"} ${s.writeP95.toFixed(2)}`,
    ];
    return reply.type('text/plain').send(lines.join('\n') + '\n');
  });

  app.post('/api/demo/reset', async () => {
    await demo.reset();
    // Answer once the sample products are in, so the next click sees them.
    for (let i = 0; i < 100 && (await store.jobs.countDocuments({ state: { $in: ['queued', 'processing'] } })); i++) await sleep(50);
    return { ok: true };
  });

  app.post('/api/demo/advisory', async () => {
    await store.advisories.updateOne({ _id: ADVISORY._id }, { $setOnInsert: { ...ADVISORY, publishedAt: new Date() } }, { upsert: true });
    return { ok: true };
  });

  app.post('/api/demo/load', async () => demo.load(500));

  app.post<{ Params: { kind: string } }>('/api/demo/fault/:kind', async (req, reply) => {
    const [, , direct] = PRODUCTS[0]!;
    const version = `4.2.${++crafted}`;
    const { kind } = req.params;
    if (kind === 'crash') return enqueue(store, cycloneDx('fleet-gateway', version, direct), { label: 'worker crash', fault: 'crash' });
    if (kind === 'db-errors') return enqueue(store, cycloneDx('fleet-gateway', version, direct), { label: 'database errors', fault: 'db-errors' });
    if (kind === 'broken') return enqueue(store, `{"bomFormat":"CycloneDX","components":[{"version":"${version}"}]}`, { label: 'broken upload' });
    if (kind === 'duplicate') {
      const [product, v, libs] = PRODUCTS[1]!;
      return enqueue(store, cycloneDx(product, v, libs), { label: 'supplier upload' });
    }
    return reply.code(404).send({ error: 'unknown demo action' });
  });

  app.post<{ Params: { id: string } }>('/api/jobs/:id/replay', async (req, reply) => {
    if (!ObjectId.isValid(req.params.id) || !(await replay(store, new ObjectId(req.params.id)))) return reply.code(404).send({ error: 'no dead-letter job with that id' });
    return { ok: true };
  });

  return { app, demo };
}
