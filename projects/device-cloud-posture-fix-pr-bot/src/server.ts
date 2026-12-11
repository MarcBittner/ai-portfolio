import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createServer, IncomingMessage, ServerResponse } from 'node:http';
import { extname, join, normalize } from 'node:path';
import { INVENTORY, SAMPLE_REPO } from './data';
import { formatReport, runEval } from './eval';
import { applyFix, iamFix } from './fixes';
import { gapReport } from './gap';
import { llmAvailable, Model, Note, proposeActions, reviewerNote } from './llm';
import { buildPr, ownerNote, PrDraft, templateNote } from './pr';
import { RULES, scan, score } from './rules';
import { Files, Finding } from './types';

type Mode = 'deterministic' | 'model' | 'broad';

interface Session {
  files: Files;
  merged: string[];
  open: Record<string, { mode: Mode; actions?: string[] }>;
  modelCalls: number;
  touched: number;
}

const sessions = new Map<string, Session>();
const MAX_SESSIONS = 300;
const MAX_MODEL_CALLS = 14;
const report = runEval();
const PUBLIC = join(__dirname, '..', '..', 'public');
const TYPES: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };

function session(sid: string): Session {
  let s = sessions.get(sid);
  if (!s) {
    if (sessions.size >= MAX_SESSIONS) {
      const oldest = [...sessions.entries()].sort((a, b) => a[1].touched - b[1].touched)[0];
      sessions.delete(oldest[0]);
    }
    s = { files: { ...SAMPLE_REPO }, merged: [], open: {}, modelCalls: 0, touched: 0 };
    sessions.set(sid, s);
  }
  s.touched = Date.now();
  return s;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(body));
};

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let n = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    n += (c as Buffer).length;
    if (n > 4096) throw new Error('body too large');
    chunks.push(c as Buffer);
  }
  return chunks.length ? JSON.parse(Buffer.concat(chunks).toString()) : {};
}

function visitor(req: IncomingMessage): string {
  return String(req.headers['x-forwarded-for'] ?? req.socket.remoteAddress ?? '').split(',')[0].trim();
}

function view(s: Session) {
  const findings = scan(s.files, INVENTORY);
  return {
    files: s.files,
    findings: findings.map((f) => ({ ...f, fixable: !f.exception })),
    score: score(findings),
    gap: gapReport(findings),
    merged: s.merged,
    model: { configured: llmAvailable(), callsLeft: MAX_MODEL_CALLS - s.modelCalls },
  };
}

function usageOf(f: Finding, s: Session) {
  const role = f.address.split('.')[1];
  return INVENTORY.usage[role];
}

async function openPr(s: Session, f: Finding, mode: Mode, vis: string) {
  const context = ownerNote(s.files, f);
  const note = async (summary: string): Promise<Note> => {
    if (s.modelCalls >= MAX_MODEL_CALLS) return { text: templateNote(f, summary), source: 'template', tier: 'none', label: 'model-call limit for this session reached; template text used' };
    s.modelCalls++;
    return reviewerNote(f, summary, templateNote(f, summary), vis, context);
  };

  if (f.exception) {
    const text = `Exception request for ${f.address}: ${f.exception}.`;
    return { refused: true, exception: f.exception, issue: { title: `${f.rule} exception review: ${f.address}`, body: text }, note: await note(`Open an exception request instead of a change. ${f.exception}`) };
  }

  let pr: PrDraft | null;
  let proposal: { source: string; actions: string[] | null; tier?: string; label?: string; raw?: string } | undefined;
  let actions: string[] | undefined;
  if (f.rule === 'IAM-001' && mode !== 'deterministic') {
    const use = usageOf(f, s)!;
    if (mode === 'broad') {
      actions = ['s3:*'];
      proposal = { source: 'simulated bad proposal', actions };
    } else if (s.modelCalls >= MAX_MODEL_CALLS) {
      return { blocked: 'model-call limit for this session reached' };
    } else {
      s.modelCalls++;
      const p = await proposeActions(f.address.split('.')[1], ['s3:*', 'kms:*'], use.actions, vis);
      const m: Model = p.model;
      proposal = { source: 'model', actions: p.actions, tier: m.tier, label: m.label, raw: m.text.slice(0, 300) };
      if (!p.actions) return { proposal, blocked: `The model did not return a usable JSON list of actions (${m.error ?? 'unparseable output'}). No PR was opened.` };
      actions = p.actions;
    }
    const fix = iamFix(s.files, f, INVENTORY, actions, use.resources);
    pr = fix ? buildPr(s.files, f, INVENTORY, fix.files, fix.summary) : null;
  } else {
    pr = buildPr(s.files, f, INVENTORY);
  }
  if (!pr) return { blocked: 'no fix available for this finding' };
  s.open[f.id] = { mode, actions };
  const n = pr.passed ? await note(pr.summary) : { text: 'Not written: the PR is blocked by the gate.', source: 'template' as const, tier: 'none', label: '' };
  return { pr: { ...pr, after: undefined }, note: n, proposal };
}

function rebuild(s: Session, f: Finding): PrDraft | null {
  const o = s.open[f.id];
  if (o?.actions) {
    const fix = iamFix(s.files, f, INVENTORY, o.actions, usageOf(f, s)?.resources);
    return fix ? buildPr(s.files, f, INVENTORY, fix.files, fix.summary) : null;
  }
  const fix = applyFix(s.files, f, INVENTORY);
  return fix ? buildPr(s.files, f, INVENTORY, fix.files, fix.summary) : null;
}

async function api(req: IncomingMessage, res: ServerResponse, url: URL) {
  const path = url.pathname;
  if (path === '/api/eval') return send(res, 200, { report, text: formatReport(report), rules: RULES });
  const body = req.method === 'POST' ? await readJson(req) : {};
  const sid = String(body.sid ?? url.searchParams.get('sid') ?? '').slice(0, 64) || randomUUID();
  const s = session(sid);
  if (path === '/api/state') return send(res, 200, { sid, ...view(s) });
  if (path === '/api/reset') {
    sessions.delete(sid);
    return send(res, 200, { sid, ...view(session(sid)) });
  }
  const f = scan(s.files, INVENTORY).find((x) => x.id === body.findingId);
  if (!f) return send(res, 404, { error: 'finding not found (already fixed?)' });
  if (path === '/api/pr') {
    const mode = (['model', 'broad'].includes(String(body.mode)) ? body.mode : 'deterministic') as Mode;
    return send(res, 200, await openPr(s, f, mode, visitor(req)));
  }
  if (path === '/api/decide') {
    if (!body.approve) {
      delete s.open[f.id];
      return send(res, 200, { closed: true, ...view(s) });
    }
    const pr = rebuild(s, f);
    if (!pr?.passed) return send(res, 409, { error: 'the gate does not pass on the current base: nothing merged' });
    s.files = pr.after;
    s.merged.push(f.id);
    delete s.open[f.id];
    return send(res, 200, { ...view(s), mergedFinding: f.id });
  }
  return send(res, 404, { error: 'not found' });
}

export const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url ?? '/', 'http://x');
    if (url.pathname === '/health') return send(res, 200, { ok: true, model: llmAvailable() });
    if (url.pathname.startsWith('/api/')) return await api(req, res, url);
    const rel = url.pathname === '/' ? 'index.html' : normalize(url.pathname).replace(/^(\.\.[/\\])+/, '');
    const data = await readFile(join(PUBLIC, rel));
    res.writeHead(200, { 'content-type': TYPES[extname(rel)] ?? 'application/octet-stream' });
    res.end(data);
  } catch (e) {
    const missing = (e as NodeJS.ErrnoException).code === 'ENOENT';
    send(res, missing ? 404 : 400, { error: missing ? 'not found' : String((e as Error).message) });
  }
});

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  server.listen(port, () => console.log(`device-cloud-posture-fix-pr-bot on :${port} model=${llmAvailable()}`));
}
