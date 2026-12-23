'use strict';
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { load, plain } = require('./scripts');
const { SYSTEMS, BACKLOG } = require('./data');

const policy = load('AccessRequestPolicy');
const backlog = load('AutomationBacklog');
const MODES = ['healthy', 'timeout-after-save', 'fails-twice', 'down'];
const MAX_ATTEMPTS = 3;
const MAX_REQUESTS = 100;
const STATIC = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript; charset=utf-8'],
  '/style.css': ['style.css', 'text/css; charset=utf-8'],
};

function freshState() {
  return { votes: {}, requests: [], accounts: new Map(), records: new Map(), hits: new Map(), next: 1001 };
}

function createApp({ retryDelayMs = 250 } = {}) {
  let state = freshState();
  let base = '';

  const view = () => {
    const done = state.requests.filter((r) => r.state === 'Closed complete').length;
    const access = BACKLOG.find((b) => b.id === 'access');
    return {
      systems: SYSTEMS,
      backlog: plain(backlog.rank(BACKLOG.map((b) => ({ ...b, votes: b.votes + (state.votes[b.id] || 0) })))),
      requests: [...state.requests].reverse().map((r) => ({
        ...r, accounts: [...state.accounts.values()].filter((a) => a.request === r.number).length,
      })),
      results: { completed: done, minutesAvoided: done * access.minutesEach },
    };
  };

  // Stand-ins for the identity service and asset database, reached over real HTTP.
  function mock(req, res, body) {
    const key = req.headers['idempotency-key'];
    if (!key) return send(res, 400, { error: 'Idempotency-Key required' });
    if (req.url === '/mock/cmdb/v1/access-records') {
      if (!state.records.has(key)) state.records.set(key, { id: `REC-${state.records.size + 1}`, ...body });
      return send(res, 201, state.records.get(key));
    }
    const mode = req.headers['x-simulate'];
    const hits = (state.hits.get(key) || 0) + 1;
    state.hits.set(key, hits);
    if (mode === 'down' || (mode === 'fails-twice' && hits <= 2)) return send(res, 503, { error: 'unavailable' });
    const existed = state.accounts.has(key);
    if (!existed) state.accounts.set(key, { id: `ACC-${state.accounts.size + 1}`, ...body });
    if (mode === 'timeout-after-save' && hits === 1) return send(res, 504, { error: 'saved, but the reply timed out' });
    return send(res, existed ? 200 : 201, state.accounts.get(key));
  }

  async function call(request, step, url, body, headers) {
    const key = `${request.number}:${step}`;
    for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
      let status = 0;
      let reply = null;
      try {
        const response = await fetch(base + url, {
          method: 'POST',
          headers: { 'content-type': 'application/json', 'idempotency-key': key, ...headers },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(4000),
        });
        status = response.status;
        reply = await response.json();
      } catch {
        status = 0;
      }
      request.calls.push({ step, method: 'POST', url, key, attempt, status, result: reply && (reply.id || reply.error) || 'no answer' });
      if (status === 200 || status === 201) return { ok: true, reply };
      if (!policy.isRetryable(status) || attempt === MAX_ATTEMPTS) return { ok: false, status };
      await new Promise((resolve) => setTimeout(resolve, retryDelayMs * attempt));
    }
    return { ok: false, status: 0 };
  }

  async function runFlow(request) {
    request.state = 'Running';
    request.failure = null;
    const body = { request: request.number, staffId: request.staffId, system: request.system, role: request.role };
    const account = await call(request, 'create-account', '/mock/identity/v1/accounts', body, { 'x-simulate': request.identity });
    const record = account.ok
      ? await call(request, 'record-access', '/mock/cmdb/v1/access-records', { ...body, account: account.reply.id }, {})
      : null;
    const failed = !account.ok ? account : !record.ok ? record : null;
    if (failed) {
      request.state = 'Needs attention';
      request.failure = `HTTP ${failed.status}. ${policy.likelyCause(failed.status)}`;
    } else {
      request.state = 'Closed complete';
    }
  }

  function send(res, status, payload, type = 'application/json') {
    res.writeHead(status, {
      'content-type': type,
      'cache-control': 'no-store',
      'x-content-type-options': 'nosniff',
      'content-security-policy': "default-src 'self'",
    });
    res.end(type === 'application/json' ? JSON.stringify(payload) : payload);
  }

  async function readBody(req) {
    let text = '';
    for await (const chunk of req) {
      text += chunk;
      if (text.length > 4096) throw new Error('too large');
    }
    const parsed = text ? JSON.parse(text) : {};
    if (!parsed || typeof parsed !== 'object') throw new Error('not an object');
    return parsed;
  }

  async function route(req, res) {
    const url = req.url.split('?')[0];
    if (req.method === 'GET' || req.method === 'HEAD') {
      if (url === '/health') return send(res, 200, { status: 'ok' });
      if (url === '/api/state') return send(res, 200, view());
      if (STATIC[url]) {
        const [file, type] = STATIC[url];
        return send(res, 200, fs.readFileSync(path.join(__dirname, '..', 'public', file)), type);
      }
      return send(res, 404, { error: 'not found' });
    }
    if (req.method !== 'POST') return send(res, 405, { error: 'method not allowed' });
    let body;
    try {
      body = await readBody(req);
    } catch {
      return send(res, 400, { error: 'bad request body' });
    }
    if (url.startsWith('/mock/')) return mock(req, res, body);
    if (url === '/api/reset') {
      state = freshState();
      return send(res, 200, view());
    }
    const vote = url.match(/^\/api\/backlog\/([a-z]+)\/vote$/);
    if (vote) {
      if (!BACKLOG.some((b) => b.id === vote[1])) return send(res, 404, { error: 'unknown ticket type' });
      state.votes[vote[1]] = Math.min((state.votes[vote[1]] || 0) + 1, 50);
      return send(res, 200, view());
    }
    if (url === '/api/requests') {
      const system = SYSTEMS.find((s) => s.id === body.system);
      const request = {
        staffId: String(body.staffId || '').trim().toUpperCase().slice(0, 12),
        system: String(body.system || ''),
        role: String(body.role || ''),
        reason: String(body.reason || '').trim().slice(0, 200),
        identity: MODES.includes(body.identity) ? body.identity : 'healthy',
      };
      const errors = plain(policy.validate(request, system));
      if (errors.length) return send(res, 422, { error: errors.join(' ') });
      if (state.requests.length >= MAX_REQUESTS) state = freshState();
      Object.assign(request, {
        number: `REQ${state.next++}`,
        systemName: system.name,
        approvals: plain(policy.approvals(request, system)).map((who) => ({ who, approved: false })),
        state: 'Waiting for approval',
        calls: [],
        failure: null,
      });
      state.requests.push(request);
      return send(res, 201, view());
    }
    const action = url.match(/^\/api\/requests\/(REQ\d+)\/(approve|replay)$/);
    if (!action) return send(res, 404, { error: 'not found' });
    const request = state.requests.find((r) => r.number === action[1]);
    if (!request) return send(res, 404, { error: 'That request is gone. Reload the page.' });
    if (action[2] === 'approve') {
      const next = request.approvals.find((a) => !a.approved);
      if (request.state !== 'Waiting for approval' || !next || next.who !== body.who) {
        return send(res, 409, { error: 'That approval is not open.' });
      }
      next.approved = true;
      if (request.approvals.every((a) => a.approved)) await runFlow(request);
    } else {
      if (request.state !== 'Needs attention') return send(res, 409, { error: 'Only a failed request can be replayed.' });
      // Replay stands for the target system being back.
      request.identity = 'healthy';
      await runFlow(request);
    }
    return send(res, 200, view());
  }

  const server = http.createServer((req, res) => {
    route(req, res).catch((error) => {
      console.error(error);
      if (!res.headersSent) send(res, 500, { error: 'server error' });
    });
  });
  server.on('listening', () => { base = `http://127.0.0.1:${server.address().port}`; });
  return server;
}

module.exports = { createApp };
