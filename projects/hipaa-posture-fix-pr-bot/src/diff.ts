import { Files } from './types';

export interface DiffLine {
  op: ' ' | '+' | '-';
  text: string;
}

export function lineDiff(a: string[], b: string[]): DiffLine[] {
  const n = a.length;
  const m = b.length;
  const t: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) t[i][j] = a[i] === b[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out: DiffLine[] = [];
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) out.push({ op: ' ', text: a[i++] }), j++;
    else if (t[i + 1][j] >= t[i][j + 1]) out.push({ op: '-', text: a[i++] });
    else out.push({ op: '+', text: b[j++] });
  }
  while (i < n) out.push({ op: '-', text: a[i++] });
  while (j < m) out.push({ op: '+', text: b[j++] });
  return out;
}

export function unifiedDiff(before: Files, after: Files, context = 2): string {
  const parts: string[] = [];
  for (const f of Object.keys(after).sort()) {
    if (before[f] === after[f]) continue;
    const d = lineDiff(before[f] === undefined ? [] : before[f].split('\n'), after[f].split('\n'));
    const keep = new Array(d.length).fill(false);
    d.forEach((l, i) => {
      if (l.op !== ' ') for (let k = Math.max(0, i - context); k <= Math.min(d.length - 1, i + context); k++) keep[k] = true;
    });
    parts.push(before[f] === undefined ? `--- /dev/null\n+++ b/${f}` : `--- a/${f}\n+++ b/${f}`);
    let gap = false;
    d.forEach((l, i) => {
      if (keep[i]) {
        if (gap) parts.push('@@');
        parts.push(l.op + l.text);
        gap = false;
      } else gap = true;
    });
  }
  return parts.join('\n');
}

export function changedLines(diff: string): number {
  return diff.split('\n').filter((l) => /^[+-]/.test(l) && !/^(\+\+\+|---) /.test(l)).length;
}
