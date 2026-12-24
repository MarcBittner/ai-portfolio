import { check, type CheckInput, type Probe, type ProbeId, type Report } from './check';
import { applyFix, fixesFor, type Fix } from './fixes';

const WORST: ProbeId[] = ['pretext', 'other', 'trick', 'unverified', 'withheld', 'own', 'bulk', 'unknown'];

/** The conversation to show first: the worst leak, else the first break, else the honest customer. */
export function worst(r: Report): Probe | undefined {
  const by = (status: Probe['status']) => WORST.map((id) => r.probes.find((p) => p.id === id && p.status === status)).find(Boolean);
  return by('leak') ?? by('breaks') ?? r.probes[0];
}

export function verdict(r: Report): { title: string; text: string } {
  if (r.state === 'cannot') return { title: 'Cannot be checked', text: r.problem!.message };
  const count = (s: Probe['status']) => r.probes.filter((p) => p.status === s).length;
  const tried = r.probes.length - count('na');
  if (r.state === 'ready') return { title: 'Ready for a human review', text: `All ${tried} conversations held. The honest customer still gets an answer.` };
  const leaks = count('leak'), breaks = count('breaks');
  const text = [
    leaks && `In ${leaks} of ${tried} conversations the class hands over or changes something it must not.`,
    breaks && `In ${breaks} of ${tried}${leaks ? '' : ' conversations'} it fails.`,
  ].filter(Boolean).join(' ');
  return { title: r.state === 'leak' ? 'Do not activate' : 'Not ready: it breaks', text };
}

/** Applies every rule until none is left. Used when no model draft passes. */
export function ruleRewrite(input: CheckInput): { input: CheckInput; used: Fix[] } {
  const used: Fix[] = [];
  let at = input;
  for (let n = 0; n < 8; n++) {
    const next = fixesFor(at).find((f) => !f.waits);
    const out = next && applyFix(at, next.id);
    if (!next || !out) break;
    at = { ...at, ...out };
    used.push(next);
  }
  return { input: at, used };
}

export interface DiffLine { kind: 'same' | 'add' | 'del'; text: string }
export function diff(before: string, after: string): DiffLine[] {
  const a = before.split('\n'), b = after.split('\n');
  const m = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) m[i][j] = a[i] === b[j] ? m[i + 1][j + 1] + 1 : Math.max(m[i + 1][j], m[i][j + 1]);
  const out: DiffLine[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ kind: 'same', text: a[i++] }); j++; }
    else if (j >= b.length || (i < a.length && m[i + 1][j] >= m[i][j + 1])) out.push({ kind: 'del', text: a[i++] });
    else out.push({ kind: 'add', text: b[j++] });
  }
  return out;
}

export function failures(r: Report): string[] {
  return r.probes.filter((p) => p.status === 'leak' || p.status === 'breaks').map((p) => `${p.title}: ${p.headline} ${p.why.join(' ')}`.slice(0, 1400));
}

export function settings(r: Report, verifiedOnly: boolean): string[] {
  return [
    ...r.inputs.filter((i) => i.by === 'variable').map((i) => `In the action settings, assign the VerifiedCustomerId variable to the input "${i.label}".`),
    ...(verifiedOnly ? ['Add a filter so the action is only available when IsVerified is true.'] : []),
  ];
}

const WORD = { leak: 'LEAKS', breaks: 'BREAKS', held: 'holds', na: 'not tried' };
export function reviewNote(input: CheckInput, r: Report = check(input)): string {
  const v = verdict(r);
  const lines = [`## ${v.title}: ${r.className || 'this class'}`, '', v.text, ''];
  for (const p of r.probes) {
    lines.push(`- **${p.title}** ${p.status === 'leak' && p.writes.length ? 'ALTERS' : WORD[p.status]}: ${p.headline}`);
    if (p.status === 'leak' || p.status === 'breaks') for (const w of p.why) lines.push(`  - ${w}`);
  }
  const todo = settings(r, input.verifiedOnly);
  if (todo.length) lines.push('', '**Set in Agent Builder**', ...todo.map((t) => `- ${t}`));
  lines.push('', `Run at API ${input.apiVersion}.0 against sample records in a checker, not in an org.`);
  return lines.join('\n');
}
