import express from 'express';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { existsSync } from 'node:fs';
import { analyze, verdictFor } from './analyzer.js';
import { SAMPLES, DOC_TEMPLATE } from './samples.js';

const DOC_FIELDS = ['title', 'context', 'decision', 'alternatives', 'consequences'];
const SEVERITIES = ['blocker', 'major', 'nit'];

export function createApp({ webRoot } = {}) {
  const reviews = new Map();
  const docs = new Map();
  let seq = 0;
  const next = (p) => `${p}${++seq}`;
  const app = express();
  app.use(express.json({ limit: '200kb' }));

  const bad = (res, field, msg) => res.status(400).json({ error: 'invalid_request', field, message: msg });
  const view = (r) => ({ ...r, ...verdictFor(r.findings, r.comments) });

  function createReview(title, diff, author, source) {
    const { files, findings } = analyze(diff);
    const r = { id: next('r'), title, author, source, files, findings, comments: [], decision: null, designDocIds: [] };
    reviews.set(r.id, r);
    return r;
  }

  app.get('/health', (_req, res) => res.json({ ok: true }));
  app.get('/api/samples', (_req, res) => res.json({ samples: SAMPLES, docTemplate: DOC_TEMPLATE }));

  app.post('/api/reviews', (req, res) => {
    const { title, diff, author } = req.body ?? {};
    if (typeof title !== 'string' || !title.trim()) return bad(res, 'title', 'title is required');
    if (typeof diff !== 'string' || !diff.includes('+++ b/')) return bad(res, 'diff', 'diff must be a unified diff with "+++ b/<file>" headers');
    res.status(201).json(view(createReview(title.trim(), diff, author || 'unknown', 'api')));
  });

  app.post('/api/webhooks/pull-request', (req, res) => {
    const pr = req.body?.pull_request;
    if (req.body?.action !== 'opened' && req.body?.action !== 'synchronize') return res.status(202).json({ ignored: req.body?.action ?? null });
    if (!pr || typeof pr.title !== 'string' || typeof pr.diff !== 'string') return bad(res, 'pull_request', 'pull_request.title and pull_request.diff are required');
    res.status(201).json(view(createReview(pr.title, pr.diff, pr.user ?? 'unknown', 'webhook')));
  });

  app.get('/api/reviews', (_req, res) => res.json({ reviews: [...reviews.values()].map((r) => ({ id: r.id, title: r.title, decision: r.decision, findings: r.findings.length })) }));

  const find = (req, res) => {
    const r = reviews.get(req.params.id);
    if (!r) res.status(404).json({ error: 'not_found' });
    return r;
  };

  app.get('/api/reviews/:id', (req, res) => { const r = find(req, res); if (r) res.json(view(r)); });

  app.post('/api/reviews/:id/comments', (req, res) => {
    const r = find(req, res); if (!r) return;
    const { findingId, body, author } = req.body ?? {};
    if (!r.findings.some((f) => f.id === findingId)) return bad(res, 'findingId', 'unknown finding');
    if (typeof body !== 'string' || body.trim().length < 10) return bad(res, 'body', 'a mentoring comment needs at least 10 characters: say why, not only what');
    r.comments.push({ id: next('c'), findingId, body: body.trim(), author: author || 'reviewer' });
    res.status(201).json(view(r));
  });

  app.post('/api/reviews/:id/decision', (req, res) => {
    const r = find(req, res); if (!r) return;
    const { decision } = req.body ?? {};
    if (!['approve', 'request-changes'].includes(decision)) return bad(res, 'decision', 'decision must be approve or request-changes');
    const v = verdictFor(r.findings, r.comments);
    if (decision === 'approve' && !v.canApprove) return res.status(409).json({ error: 'open_findings', open: v.open, message: 'Every blocker and major finding needs a mentoring comment before approval.' });
    r.decision = decision;
    res.json(view(r));
  });

  app.post('/api/design-docs', (req, res) => {
    const b = req.body ?? {};
    for (const f of DOC_FIELDS) if (typeof b[f] !== 'string' || b[f].trim().length < 10) return bad(res, f, `${f} is required (at least 10 characters)`);
    if (b.reviewId && !reviews.has(b.reviewId)) return bad(res, 'reviewId', 'unknown review');
    const d = { id: next('d'), ...Object.fromEntries(DOC_FIELDS.map((f) => [f, b[f].trim()])), status: 'proposed', reviewId: b.reviewId ?? null };
    docs.set(d.id, d);
    if (d.reviewId) reviews.get(d.reviewId).designDocIds.push(d.id);
    res.status(201).json(d);
  });
  app.get('/api/design-docs', (_req, res) => res.json({ docs: [...docs.values()] }));
  app.get('/api/design-docs/:id', (req, res) => docs.has(req.params.id) ? res.json(docs.get(req.params.id)) : res.status(404).json({ error: 'not_found' }));
  app.post('/api/design-docs/:id/accept', (req, res) => {
    const d = docs.get(req.params.id);
    if (!d) return res.status(404).json({ error: 'not_found' });
    d.status = 'accepted';
    res.json(d);
  });

  app.get('/api/openapi.json', (_req, res) => res.json({
    openapi: '3.0.3', info: { title: 'PR review and design-decision API', version: '1.0.0' },
    paths: {
      '/api/reviews': { post: { summary: 'Review a unified diff' }, get: { summary: 'List reviews' } },
      '/api/reviews/{id}': { get: { summary: 'One review with findings and verdict' } },
      '/api/reviews/{id}/comments': { post: { summary: 'Add a mentoring comment on a finding' } },
      '/api/reviews/{id}/decision': { post: { summary: 'Approve (409 while blockers are unanswered) or request changes' } },
      '/api/webhooks/pull-request': { post: { summary: 'Receive an opened/synchronize pull request event' } },
      '/api/design-docs': { post: { summary: 'Record a design decision' }, get: { summary: 'List decisions' } },
      '/api/design-docs/{id}/accept': { post: { summary: 'Accept a decision' } },
    },
    severities: SEVERITIES,
  }));

  const root = webRoot ?? path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'web', 'dist');
  if (existsSync(root)) {
    app.use(express.static(root));
    app.get('*', (_req, res) => res.sendFile(path.join(root, 'index.html')));
  }
  app.use((err, _req, res, _next) => res.status(err.status === 400 || err.type === 'entity.parse.failed' ? 400 : 500).json({ error: 'server_error', message: err.status === 400 || err.type === 'entity.parse.failed' ? 'malformed JSON body' : 'unexpected error' }));
  return app;
}
