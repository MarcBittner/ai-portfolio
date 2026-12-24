export interface Line {
  kind: "same" | "add" | "del";
  text: string;
  oldNo: number | null;
  newNo: number | null;
}

export function diffLines(before: string, after: string): Line[] {
  const a = before.split("\n");
  const b = after.split("\n");
  const len = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--) len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const out: Line[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) out.push({ kind: "same", text: a[i], oldNo: ++i, newNo: ++j });
    else if (i < a.length && (j === b.length || len[i + 1][j] >= len[i][j + 1])) out.push({ kind: "del", text: a[i], oldNo: ++i, newNo: null });
    else out.push({ kind: "add", text: b[j], oldNo: null, newNo: ++j });
  }
  return out;
}

/** Runs of changed lines, as index ranges into the diff. */
export function hunks(lines: Line[]): [number, number][] {
  const out: [number, number][] = [];
  lines.forEach((l, i) => {
    if (l.kind === "same") return;
    const last = out[out.length - 1];
    if (last && last[1] === i) last[1] = i + 1;
    else out.push([i, i + 1]);
  });
  return out;
}

export function undo(lines: Line[], ranges: [number, number][]): string {
  const undone = (i: number) => ranges.some(([from, to]) => i >= from && i < to);
  return lines.filter((l, i) => (undone(i) ? l.kind !== "add" : l.kind !== "del")).map((l) => l.text).join("\n");
}
