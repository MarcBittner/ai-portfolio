'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const platform = require('./platform');
const { draft, ASK } = require('./model');
const { releaseCheck, VERSIONS } = require('./release');
const { propose, ROUTES } = require('./triage');
const { replay } = require('./flow');
const { OPEN, SEED_FEEDBACK } = require('./data');

const PAGE = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'));
const CLIENT_SCRIPT = platform.source('client_scripts/resolve_fields.js');
const ROLES = { agent: ['itil'], requester: [] };
const SCRIPTS = ['acl/incident.read.js', 'script_includes/IncidentAiContext.js', 'script_includes/ResolutionDraft.js', 'business_rules/set_priority.js', 'client_scripts/resolve_fields.js', 'flow/create_alert_ticket_v2.js'];
const sessions = new Map();

function session(id) {
  const key = /^[\w-]{8,40}$/.test(id || '') ? id : 'shared';
  if (!sessions.has(key)) {
    if (sessions.size >= 200) sessions.delete(sessions.keys().next().value);
    const incidents = OPEN.map((i) => platform.runSetPriority({ ...i }));
    sessions.set(key, { incidents, feedback: SEED_FEEDBACK.slice() });
  }
  return sessions.get(key);
}

function feedbackSummary(feedback) {
  const fields = ['category', 'assignment_group', 'urgency', 'next_step'].map((field) => {
    const all = feedback.filter((f) => f.field === field);
    return { field, total: all.length, accepted: all.filter((f) => f.accepted).length, reasons: all.filter((f) => !f.accepted).map((f) => f.reason) };
  });
  const rate = (f) => (f.total ? f.accepted / f.total : 1);
  return { fields, fix_first: fields.reduce((a, b) => (rate(b) < rate(a) ? b : a)).field };
}

function fail(status, message) {
  return Object.assign(new Error(message), { status });
}

async function handle(method, url, body, state) {
  const find = (number) => {
    const found = state.incidents.find((i) => i.number === number);
    if (!found) throw fail(404, 'no such incident');
    return found;
  };
  const route = `${method} ${url.pathname}`;
  if (route === 'GET /health') return { status: 'ok' };
  if (route === 'GET /api/incidents') {
    return state.incidents.map(({ number, short_description, priority, assignment_group, category, urgency, impact }) => ({ number, short_description, priority, assignment_group, category, urgency, impact }));
  }
  if (route === 'POST /api/draft') {
    if (!Object.hasOwn(ASK, body.skill) || !Object.hasOwn(ROLES, body.role)) throw fail(422, 'unknown skill or role');
    find(body.number);
    const options = VERSIONS['1.1'];
    const context = platform.buildContext(state.incidents, body.number, ROLES[body.role], options);
    let out;
    try {
      out = await draft(body.skill, context, options);
    } catch (error) {
      throw fail(424, 'The model did not answer. Try again.');
    }
    return { ...out, sent: context.fields, withheld: context.withheld };
  }
  if (route === 'POST /api/triage') return { suggestions: propose(find(body.number)) };
  if (route === 'POST /api/decide') {
    const incident = find(body.number);
    const suggestions = propose(incident);
    const decisions = Array.isArray(body.decisions) ? body.decisions : [];
    const changes = suggestions.map((s) => {
      const d = decisions.find((x) => x && x.field === s.field);
      if (!d) throw fail(422, `decide ${s.field} first`);
      if (d.accept === true) return { field: s.field, accepted: true, reason: '', value: s.value };
      const value = String(d.value || '').trim();
      const reason = String(d.reason || '').trim().slice(0, 160);
      if (!value || !reason) throw fail(422, `an override of ${s.field} needs a value and a reason`);
      const allowed = { category: ROUTES.map((r) => r.category), assignment_group: ['Service Desk', ...ROUTES.map((r) => r.group)], urgency: ['1', '2', '3'] }[s.field];
      if (allowed && !allowed.includes(value)) throw fail(422, `${value} is not a valid ${s.field}`);
      return { field: s.field, accepted: false, reason, value: value.slice(0, 160) };
    });
    for (const c of changes) {
      incident[c.field] = c.value;
      state.feedback.push({ field: c.field, accepted: c.accepted, reason: c.reason });
    }
    if (state.feedback.length > 500) state.feedback.splice(0, state.feedback.length - 500);
    platform.runSetPriority(incident);
    return { number: incident.number, priority: incident.priority, assignment_group: incident.assignment_group };
  }
  if (route === 'GET /api/release') {
    const version = url.searchParams.get('version');
    if (!Object.hasOwn(VERSIONS, version)) throw fail(422, 'unknown version');
    return releaseCheck(version);
  }
  if (route === 'GET /api/flow') return replay(url.searchParams.get('version') === 'v2' ? 'v2' : 'v1');
  if (route === 'GET /api/feedback') return feedbackSummary(state.feedback);
  if (route === 'GET /api/scripts') return SCRIPTS.map((file) => ({ file, source: platform.source(file) }));
  throw fail(404, 'not found');
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
      raw += chunk;
      if (raw.length > 8192) { reject(fail(413, 'request too large')); req.destroy(); }
    });
    req.on('end', () => {
      try { resolve(raw ? JSON.parse(raw) || {} : {}); } catch { reject(fail(400, 'bad JSON')); }
    });
    req.on('error', reject);
  });
}

function createServer() {
  return http.createServer(async (req, res) => {
    const send = (status, type, data) => {
      res.writeHead(status, { 'content-type': type, 'cache-control': 'private, no-store' });
      res.end(data);
    };
    try {
      const url = new URL(req.url, 'http://localhost');
      if (req.method === 'GET' && url.pathname === '/') return send(200, 'text/html; charset=utf-8', PAGE);
      if (req.method === 'GET' && url.pathname === '/client-script') return send(200, 'text/javascript', CLIENT_SCRIPT);
      const body = req.method === 'POST' ? await readBody(req) : {};
      const result = await handle(req.method, url, body, session(req.headers['x-session']));
      return send(200, 'application/json', JSON.stringify(result));
    } catch (error) {
      const status = error.status || 500;
      return send(status, 'application/json', JSON.stringify({ error: status === 500 ? 'server error' : error.message }));
    }
  });
}

if (require.main === module) {
  createServer().listen(Number(process.env.PORT) || 8080, '0.0.0.0');
}

module.exports = { createServer };
