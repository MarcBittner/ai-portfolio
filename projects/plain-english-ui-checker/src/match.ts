import { El } from './types';

const GROUPS: string[][] = [
  ['cart', 'basket', 'bag', 'trolley'],
  ['sign', 'log', 'login', 'signin'],
  ['search', 'find', 'lookup'],
  ['add', 'buy', 'purchase'],
  ['password', 'passcode'],
];
const STOP = new Set(['in', 'the', 'a', 'an', 'to', 'your', 'field', 'page', 'button', 'link', 'tab', 'on', 'of', 'products', 'now']);

const CANON = new Map<string, string>();
for (const g of GROUPS) for (const w of g) CANON.set(w, g[0]);

export function tokens(s: string): string[] {
  const t = s
    .toLowerCase()
    .replace(/e[-\s]?mail/g, 'email')
    .replace(/\(\d+\)/g, ' ')
    .replace(/[^a-z\s]/g, ' ')
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => CANON.get(w) ?? w)
    .filter((w) => !STOP.has(w));
  return [...new Set(t)];
}

export function nameScore(intent: string, name: string): number {
  const it = tokens(intent);
  if (!it.length) return 0;
  const nt = tokens(name);
  const hit = it.filter((w) => nt.includes(w)).length;
  if (!hit) return 0;
  return hit / it.length - 0.1 * (nt.length - hit);
}

export function elementScore(intent: string, ctxWanted: string, el: El): number {
  const cw = tokens(ctxWanted);
  if (cw.length) {
    const ct = tokens(el.context);
    if (!cw.every((w) => ct.includes(w))) return 0;
  } else if (el.context) {
    return nameScore(intent, el.name) - 0.1;
  }
  return nameScore(intent, el.name);
}

export type Grounding =
  | { kind: 'found'; el: El; score: number }
  | { kind: 'disclosure'; el: El }
  | { kind: 'none'; why: string };

export function groundRules(want: 'textbox' | 'button' | 'submit', intent: string, ctx: string, els: El[]): Grounding {
  let pool = els.filter((e) => !e.collapsed);
  if (want === 'textbox') pool = pool.filter((e) => e.role === 'textbox');
  else pool = pool.filter((e) => e.role !== 'textbox');
  if (want === 'submit') {
    const subs = pool.filter((e) => e.submit);
    if (subs.length === 1) return { kind: 'found', el: subs[0], score: 1 };
    return { kind: 'none', why: `${subs.length} submit controls visible` };
  }
  const rank = (p: El[]) =>
    p
      .map((el) => ({ el, score: elementScore(intent, ctx, el) }))
      .filter((x) => x.score >= 0.5)
      .sort((a, b) => b.score - a.score);
  const top = ctx ? [] : rank(pool.filter((e) => !e.context));
  const collapsedToggle = els.find((e) => e.collapsed);
  const scored = top.length ? top : ctx ? rank(pool) : collapsedToggle ? [] : rank(pool);
  if (scored.length === 0) {
    if (collapsedToggle) return { kind: 'disclosure', el: collapsedToggle };
    return { kind: 'none', why: `no visible control matches "${intent}"` };
  }
  if (scored.length > 1 && scored[0].score - scored[1].score < 0.05) {
    return { kind: 'none', why: `ambiguous: "${scored[0].el.name}" and "${scored[1].el.name}" match equally` };
  }
  return { kind: 'found', el: scored[0].el, score: scored[0].score };
}
