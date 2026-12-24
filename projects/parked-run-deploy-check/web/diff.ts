export interface Line { kind: 'same' | 'add' | 'del' | 'gap'; text: string }

export function diffLines(before: string, after: string): Line[] {
  const a = before.trimEnd().split('\n'), b = after.trimEnd().split('\n');
  const len = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) {
    len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  }
  const out: Line[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ kind: 'same', text: a[i] }); i++; j++; }
    else if (i < a.length && (j >= b.length || len[i + 1][j] >= len[i][j + 1])) out.push({ kind: 'del', text: a[i++] });
    else out.push({ kind: 'add', text: b[j++] });
  }
  return out;
}

/** Only the changed lines with one line around them; the rest is counted. */
export function shorten(lines: Line[], around = 1): Line[] {
  const near = lines.map((_, i) => lines.slice(Math.max(0, i - around), i + around + 1).some((l) => l.kind !== 'same'));
  const out: Line[] = [];
  for (let i = 0; i < lines.length;) {
    if (near[i]) { out.push(lines[i++]); continue; }
    let n = 0;
    while (i < lines.length && !near[i]) { i++; n++; }
    out.push({ kind: 'gap', text: `${n} line${n === 1 ? '' : 's'} the same` });
  }
  return out;
}
