import { changedLines, unifiedDiff } from './diff';
import { applyFix } from './fixes';
import { attr, nameOf, parseFile, parseRepo, refTarget } from './hcl';
import { asList, readPolicy, scan, score } from './rules';
import { Files, Finding, Inventory } from './types';

export interface Check {
  name: string;
  ok: boolean;
  detail: string;
}

export interface PrDraft {
  finding: Finding;
  branch: string;
  title: string;
  summary: string;
  diff: string;
  after: Files;
  checks: Check[];
  passed: boolean;
  scoreBefore: number;
  scoreAfter: number;
}

const MAX_CHANGED_LINES = 40;

export function ownerNote(files: Files, f: Finding): string | undefined {
  const r = parseRepo(files).find((x) => x.address === f.address);
  return r?.nested.find((n) => n.type === 'tags')?.attrs.description?.value;
}

function structureOk(files: Files, changed: string[]): Check {
  const bad: string[] = [];
  for (const f of changed) {
    const text = files[f];
    const blocks = parseFile(f, text);
    const opens = text.split('\n').filter((l) => /^(resource|variable|data)(\s+"[^"]*")+\s*\{\s*$/.test(l)).length;
    if (blocks.length !== opens) bad.push(`${f}: block count`);
    for (const b of blocks) {
      for (const [k, h] of Object.entries(b.heredocs)) if (/policy/.test(k) && !readPolicy(h.text)) bad.push(`${f}: ${b.address}.${k} is not valid JSON`);
    }
  }
  return { name: 'Changed files still parse', ok: bad.length === 0, detail: bad.length ? bad.join('; ') : `${changed.length} file(s), blocks and policy JSON intact` };
}

function leastPrivilegeOk(after: Files, f: Finding, inv: Inventory): Check | null {
  if (f.rule !== 'IAM-001') return null;
  const res = parseRepo(after);
  const r = res.find((x) => x.address === f.address);
  const role = r ? nameOf(res.find((x) => x.address === refTarget(attr(r, 'role'))) ?? r) : '';
  const allowed = new Set(inv.usage[role]?.actions ?? []);
  const p = readPolicy(r?.heredocs.policy?.text ?? '');
  const granted = (p?.Statement ?? []).flatMap((s) => (s.Effect === 'Allow' ? asList(s.Action) : []));
  const extra = granted.filter((a) => !allowed.has(a));
  const dropped = [...allowed].filter((a) => !granted.includes(a));
  const ok = extra.length === 0 && dropped.length === 0;
  const detail = extra.length ? `not in the 90-day usage: ${extra.join(', ')}` : dropped.length ? `drops actions the role used, which would break it: ${dropped.join(', ')}` : `${granted.length} action(s), exactly the observed set`;
  return { name: 'Grants exactly the actions seen in the usage log', ok, detail };
}

export function gate(before: Files, after: Files, f: Finding, inv: Inventory): { checks: Check[]; diff: string; scoreAfter: number } {
  const diff = unifiedDiff(before, after);
  const changed = Object.keys(after).filter((k) => before[k] !== after[k]);
  const was = scan(before, inv);
  const now = scan(after, inv);
  const known = new Set(was.map((x) => x.id));
  const introduced = now.filter((x) => !known.has(x.id)).map((x) => x.id);
  const allowedFiles = new Set([f.file, 'guardduty.tf']);
  const lines = changedLines(diff);
  const checks: Check[] = [
    { name: 'Finding is gone on re-scan', ok: !now.some((x) => x.id === f.id), detail: now.some((x) => x.id === f.id) ? `${f.id} still reported` : `${f.id} no longer reported` },
    { name: 'No new findings introduced', ok: introduced.length === 0, detail: introduced.length ? introduced.join(', ') : 'none' },
    structureOk(after, changed),
    { name: 'Blast radius is small', ok: lines <= MAX_CHANGED_LINES && changed.every((c) => allowedFiles.has(c)), detail: `${lines} changed line(s) in ${changed.join(', ')}` },
  ];
  const lp = leastPrivilegeOk(after, f, inv);
  if (lp) checks.push(lp);
  return { checks, diff, scoreAfter: score(now) };
}

export function buildPr(files: Files, f: Finding, inv: Inventory, override?: Files, summary?: string): PrDraft | null {
  const fix = override ? { files: override, summary: summary ?? '' } : applyFix(files, f, inv);
  if (!fix) return null;
  const g = gate(files, fix.files, f, inv);
  return {
    finding: f,
    branch: `posture-bot/${f.rule.toLowerCase()}-${f.address.replace(/[^\w]+/g, '-')}`,
    title: `${f.rule}: ${f.title} (${f.address})`,
    summary: fix.summary,
    diff: g.diff,
    after: fix.files,
    checks: g.checks,
    passed: g.checks.every((c) => c.ok),
    scoreBefore: score(scan(files, inv)),
    scoreAfter: g.scoreAfter,
  };
}

export function templateNote(f: Finding, summary: string): string {
  return `${summary} This addresses ${f.rule} (HIPAA ${f.hipaa}; SOC 2 ${f.soc2}) and the change is limited to ${f.file}.`;
}

