export interface DiffLine {
  mark: " " | "+" | "-";
  text: string;
}

/** Longest common subsequence over lines; handlers are short, so the full table is fine. */
export function changedLines(before: string, after: string): DiffLine[] {
  const a = before.split("\n"), b = after.split("\n");
  const len = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--) len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const out: DiffLine[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ mark: " ", text: a[i++] }); j++; }
    else if (j >= b.length || (i < a.length && len[i + 1][j] >= len[i][j + 1])) out.push({ mark: "-", text: a[i++] });
    else out.push({ mark: "+", text: b[j++] });
  }
  return out;
}
