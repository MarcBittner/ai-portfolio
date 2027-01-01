/** Serves the page and runs the four built-in versions. Nothing a visitor types is ever run. */
import { readFileSync } from 'node:fs';
import { createServer, type ServerResponse } from 'node:http';
import { setImmediate as yieldToOthers } from 'node:timers/promises';
import { LIMITS, compile } from './apex.js';
import { judgeFirm } from './check.js';
import { ownTests } from './own-tests.js';
import { counts, openStandIns } from './stand-ins.js';
import { summary, type FirmResult } from './summary.js';
import { VERSIONS, sourceOf } from './versions.js';

const text = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8');
const dbs = openStandIns(process.env.FIRMS_DIR ?? 'firms');
const programs = new Map(VERSIONS.map((v) => [v.id as string, compile(sourceOf(v.file))]));
const setup = JSON.stringify({
  versions: VERSIONS.map((v) => ({ ...v, code: sourceOf(v.file).trimEnd() })),
  firms: counts,
  limit: LIMITS.rows,
  trust: JSON.parse(text('../data/count-result.json')),
});
const files = new Map(
  [['/', 'index.html', 'text/html'], ['/app.js', 'app.js', 'text/javascript'], ['/app.css', 'app.css', 'text/css']]
    .map(([path, file, type]) => [path, { body: text(`../web/${file}`), type: `${type}; charset=utf-8` }]),
);

function send(res: ServerResponse, status: number, type: string, body: string) {
  res.writeHead(status, { 'content-type': type, 'cache-control': 'no-cache', 'x-content-type-options': 'nosniff' });
  res.end(body);
}
const refuse = (res: ServerResponse, status: number, error: string) => send(res, status, 'application/json', JSON.stringify({ error }));

/** One line of JSON per firm, as each is done. */
async function run(res: ServerResponse, id: string) {
  const program = programs.get(id);
  if (!program) return refuse(res, 422, 'There is no such version.');
  const started = performance.now();
  res.writeHead(200, { 'content-type': 'application/x-ndjson', 'cache-control': 'no-store', 'x-accel-buffering': 'no' });
  const line = (value: unknown) => res.write(`${JSON.stringify(value)}\n`);
  line({ tests: ownTests(program) });
  const results: FirmResult[] = [];
  for (const [i, c] of counts.entries()) {
    await yieldToOthers();
    if (res.destroyed) return;
    const verdict = judgeFirm(program, dbs[i]);
    results.push({ name: c.name, waiting: c.waiting, verdict });
    line({ firm: i, verdict: { ...verdict, wrong: verdict.wrong.slice(0, 1), wrongCount: verdict.wrong.length } });
  }
  line({ done: summary(results), largest: Math.max(...results.map((r) => r.verdict.largest)), seconds: (performance.now() - started) / 1000 });
  res.end();
}

createServer((req, res) => {
  const url = new URL(req.url ?? '/', 'http://local');
  if (req.method !== 'GET' && req.method !== 'HEAD') return refuse(res, 405, 'Only reading is possible here.');
  if (url.pathname === '/health') return send(res, 200, 'text/plain', 'ok');
  if (url.pathname === '/api/setup') return send(res, 200, 'application/json', setup);
  if (url.pathname === '/api/run') {
    return void run(res, url.searchParams.get('version') ?? '').catch((e) => {
      console.error(e);
      if (!res.headersSent) refuse(res, 500, 'The run failed.'); else res.end();
    });
  }
  const file = files.get(url.pathname);
  return file ? send(res, 200, file.type, file.body) : refuse(res, 404, 'Not found.');
}).listen(Number(process.env.PORT ?? 8080), '0.0.0.0', function () { console.log(`listening on ${process.env.PORT ?? 8080}`); });

process.on('SIGTERM', () => process.exit(0));
