export type Line = { op: " " | "+" | "-"; text: string };
const lines = (s: string) => s.replace(/\n$/, "").split("\n").filter((l, i, a) => a.length > 1 || l !== "");

export function diffLines(before: string, after: string): Line[] {
  const a = lines(before), b = lines(after);
  const t = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--) t[i][j] = a[i] === b[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out: Line[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ op: " ", text: a[i] }); i++; j++; }
    else if (i < a.length && (j >= b.length || t[i + 1][j] >= t[i][j + 1])) out.push({ op: "-", text: a[i++] });
    else out.push({ op: "+", text: b[j++] });
  }
  return out;
}
export const changedLines = (before: string, after: string) => diffLines(before, after).filter((l) => l.op !== " ").length;
