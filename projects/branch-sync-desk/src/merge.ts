export interface Merge {
  text: string;
  conflicts: number;
}

// matches[i] is the line of `other` paired with line i of `base`, or -1
function matches(base: string[], other: string[]): number[] {
  const n = base.length, m = other.length;
  const len = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      len[i][j] = base[i] === other[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const out = new Array<number>(n).fill(-1);
  for (let i = 0, j = 0; i < n && j < m; ) {
    if (base[i] === other[j]) out[i++] = j++;
    else if (len[i + 1][j] >= len[i][j + 1]) i++;
    else j++;
  }
  return out;
}

/** Line-based three-way merge: a region changed on both sides in different ways is a conflict. */
export function merge3(base: string, ours: string, theirs: string, ourName = "target", theirName = "picked"): Merge {
  const split = (s: string) => (s === "" ? [] : s.replace(/\n$/, "").split("\n"));
  const b = split(base), o = split(ours), t = split(theirs);
  const mo = matches(b, o), mt = matches(b, t);
  const out: string[] = [];
  let conflicts = 0, bi = 0, oi = 0, ti = 0;
  const same = (x: string[], y: string[]) => x.length === y.length && x.every((l, i) => l === y[i]);
  while (bi < b.length || oi < o.length || ti < t.length) {
    if (bi < b.length && mo[bi] === oi && mt[bi] === ti) {
      out.push(b[bi]);
      bi++, oi++, ti++;
      continue;
    }
    let next = bi;
    while (next < b.length && !(mo[next] >= oi && mt[next] >= ti)) next++;
    const oEnd = next < b.length ? mo[next] : o.length;
    const tEnd = next < b.length ? mt[next] : t.length;
    const bs = b.slice(bi, next), os = o.slice(oi, oEnd), ts = t.slice(ti, tEnd);
    if (same(os, ts)) out.push(...os);
    else if (same(os, bs)) out.push(...ts);
    else if (same(ts, bs)) out.push(...os);
    else {
      conflicts++;
      out.push(`<<<<<<< ${ourName}`, ...os, "=======", ...ts, `>>>>>>> ${theirName}`);
    }
    bi = next, oi = oEnd, ti = tEnd;
  }
  return { text: out.length ? out.join("\n") + "\n" : "", conflicts };
}
