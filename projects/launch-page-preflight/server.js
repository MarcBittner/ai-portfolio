import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { seed, CRM_FIELDS, BUTTON_STYLES } from './lib/data.js';
import { renderPage } from './lib/components.js';
import { runChecks, setTarget } from './lib/checks.js';
import { testLead } from './lib/crm.js';
import { suggest } from './lib/ai.js';

const STATIC = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/styles.css': ['styles.css', 'text/css'] };

function view(page) {
  const checks = runChecks(page);
  return { ...page, checks, blockers: checks.filter((c) => !c.ok).length, html: renderPage(page) };
}

async function body(req) {
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 10_000) throw new Error('too large');
  }
  return JSON.parse(raw || '{}');
}

export function app() {
  let pages = seed();
  return createServer(async (req, res) => {
    const send = (status, data, type = 'application/json') => {
      res.writeHead(status, { 'content-type': `${type}; charset=utf-8`, 'cache-control': 'no-store' });
      res.end(type === 'application/json' ? JSON.stringify(data) : data);
    };
    try {
      const path = new URL(req.url, 'http://x').pathname;
      if (path === '/health') return send(200, { ok: true });
      if (req.method === 'GET' && STATIC[path]) {
        const [file, type] = STATIC[path];
        return send(200, await readFile(new URL(`./public/${file}`, import.meta.url)), type);
      }
      if (path === '/api/pages' && req.method === 'GET') {
        return send(200, { pages: pages.map(view), crmFields: CRM_FIELDS, buttonStyles: BUTTON_STYLES });
      }
      if (path === '/api/reset' && req.method === 'POST') {
        pages = seed();
        return send(200, { ok: true });
      }
      const live = path.match(/^\/p\/([\w-]+)$/);
      if (live) {
        const page = pages.find((p) => p.id === live[1] && p.published);
        return page ? send(200, renderPage(page), 'text/html') : send(404, 'This page is not published.', 'text/plain');
      }
      const m = path.match(/^\/api\/pages\/([\w-]+)\/(edit|suggest|test-lead|publish)$/);
      const page = m && pages.find((p) => p.id === m[1]);
      if (!page || req.method !== 'POST') return send(404, { error: 'Not found' });
      const input = await body(req);
      if (m[2] === 'edit') {
        if (typeof input.value !== 'string' || input.value.length > 500 || !setTarget(page, String(input.target), input.value)) {
          return send(400, { error: 'That value cannot be set.' });
        }
        page.testedOk = false;
        page.published = false;
        return send(200, view(page));
      }
      if (m[2] === 'suggest') {
        const check = runChecks(page).find((c) => c.id === input.check);
        if (!check?.fix) return send(400, { error: 'No suggestion for that check.' });
        return send(200, { ...check.fix, ...(await suggest(page, check.fix)) });
      }
      if (m[2] === 'test-lead') {
        const result = testLead(page);
        page.testedOk = result.ok;
        return send(200, result);
      }
      const { blockers } = view(page);
      if (blockers || !page.testedOk) {
        return send(409, { error: blockers ? `Publish blocked: ${blockers} checks still fail.` : 'Publish blocked: send a test lead that arrives complete first.' });
      }
      page.published = true;
      return send(200, view(page));
    } catch {
      return send(400, { error: 'Bad request' });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const port = Number(process.env.PORT ?? 8080);
  app().listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
}
