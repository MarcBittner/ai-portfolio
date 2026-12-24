import { FIGURE } from "./figures";

/**
 * A figure is one token, words and digits together. Otherwise "one hundred per cent (100%)" changed to 200 by one
 * person and 150 by another could merge word by word into "two hundred and fifty".
 */
const TOKEN = new RegExp(String.raw`⟦[\w-]+⟧|\d+(?:\.\d+)+|${FIGURE}|[\p{L}\p{M}][\p{L}\p{M}'’]*|\s+|[^\s]`, "giu");
export const tokens = (s: string): string[] => s.match(TOKEN) ?? [];

/** base[a0,a1) became other[b0,b1). */
export interface Hunk {
  a0: number;
  a1: number;
  b0: number;
  b1: number;
}

const MAX_EDITS = 1200;

export function diff(a: string[], b: string[]): Hunk[] {
  let lo = 0;
  while (lo < a.length && lo < b.length && a[lo] === b[lo]) lo++;
  let ea = a.length;
  let eb = b.length;
  while (ea > lo && eb > lo && a[ea - 1] === b[eb - 1]) ea--, eb--;
  if (ea === lo && eb === lo) return [];
  const n = ea - lo;
  const m = eb - lo;
  const whole = [{ a0: lo, a1: ea, b0: lo, b1: eb }];
  if (!n || !m) return whole;

  // Myers' shortest edit script, with a ceiling so that a pasted wall of text cannot stall the tab.
  const max = Math.min(n + m, MAX_EDITS);
  const trace: Int32Array[] = [];
  const v = new Int32Array(2 * max + 3);
  const mid = max + 1;
  let found = -1;
  for (let d = 0; d <= max && found < 0; d++) {
    trace.push(v.slice(mid - d - 1, mid + d + 2));
    for (let k = -d; k <= d; k += 2) {
      let x = k === -d || (k !== d && v[mid + k - 1] < v[mid + k + 1]) ? v[mid + k + 1] : v[mid + k - 1] + 1;
      while (x < n && x - k < m && a[lo + x] === b[lo + x - k]) x++;
      v[mid + k] = x;
      if (x >= n && x - k >= m) {
        found = d;
        break;
      }
    }
  }
  if (found < 0) return whole;

  const hunks: Hunk[] = [];
  let x = n;
  let y = m;
  for (let d = found; d > 0; d--) {
    const t = trace[d];
    const c = d + 1;
    const k = x - y;
    const down = k === -d || (k !== d && t[c + k - 1] < t[c + k + 1]);
    const pk = down ? k + 1 : k - 1;
    const px = t[c + pk];
    const py = px - pk;
    const sx = down ? px : px + 1;
    const sy = down ? py + 1 : py;
    const last = hunks[0];
    if (last && last.a0 === lo + sx + (x - sx) && x === sx && last.b0 === lo + y) {
      last.a0 = lo + px;
      last.b0 = lo + py;
    } else hunks.unshift({ a0: lo + px, a1: lo + sx, b0: lo + py, b1: lo + sy });
    x = px;
    y = py;
  }
  return joinClose(a, hunks);
}

/** Edits separated only by spaces or punctuation read as one edit. */
function joinClose(a: string[], hunks: Hunk[]): Hunk[] {
  const out: Hunk[] = [];
  for (const h of hunks) {
    const last = out[out.length - 1];
    if (last && !a.slice(last.a1, h.a0).some((t) => /[\p{L}\p{N}⟦]/u.test(t))) {
      last.a1 = h.a1;
      last.b1 = h.b1;
    } else out.push({ ...h });
  }
  return out;
}

export interface Conflict {
  drafted: string;
  now: string;
  redline: string;
}
export interface Merge {
  /** Conflicts resolved the redline's way. */
  text: string;
  conflicts: Conflict[];
  /** Merged sentences that both sides changed in different places. */
  shared: string[];
}

export function merge3(base: string, now: string, redline: string): Merge {
  const o = tokens(base);
  const a = tokens(now);
  const b = tokens(redline);
  const ha = diff(o, a);
  const hb = diff(o, b);

  const sentence: number[] = [];
  let s = 0;
  o.forEach((t, i) => {
    sentence.push(s);
    if (/^[.;:!?]$/.test(t) && (i + 1 === o.length || /^\s/.test(o[i + 1]))) s++;
    else if (t.includes("\n")) s++;
  });
  const sentenceAt = (i: number) => sentence[Math.min(i, o.length - 1)] ?? 0;

  const out: { text: string; s: number }[] = [];
  const conflicts: Conflict[] = [];
  const byNow = new Set<number>();
  const byRedline = new Set<number>();
  const touch = (set: Set<number>, h: Hunk) => {
    for (let i = h.a0; i < Math.max(h.a1, h.a0 + 1); i++) set.add(sentenceAt(i));
  };
  const side = (hs: Hunk[], other: string[], lo: number, hi: number) => {
    let at = lo;
    let text = "";
    for (const h of hs) {
      text += o.slice(at, h.a0).join("") + other.slice(h.b0, h.b1).join("");
      at = h.a1;
    }
    return text + o.slice(at, hi).join("");
  };

  let i = 0;
  let ia = 0;
  let ib = 0;
  while (ia < ha.length || ib < hb.length) {
    const lo = Math.min(ha[ia]?.a0 ?? Infinity, hb[ib]?.a0 ?? Infinity);
    let hi = lo;
    const as: Hunk[] = [];
    const bs: Hunk[] = [];
    // Touching counts as overlapping: two people working on adjoining words are working on the same thing.
    for (let grew = true; grew; ) {
      grew = false;
      while (ia < ha.length && ha[ia].a0 <= hi && (bs.length || !as.length)) hi = Math.max(hi, ha[ia].a1), as.push(ha[ia++]), (grew = true);
      while (ib < hb.length && hb[ib].a0 <= hi && (as.length || !bs.length)) hi = Math.max(hi, hb[ib].a1), bs.push(hb[ib++]), (grew = true);
    }
    for (; i < lo; i++) out.push({ text: o[i], s: sentenceAt(i) });
    const nowText = side(as, a, lo, hi);
    const redText = side(bs, b, lo, hi);
    if (as.length && bs.length && nowText !== redText) {
      conflicts.push({ drafted: o.slice(lo, hi).join("").trim(), now: nowText.trim(), redline: redText.trim() });
    } else if (as.length !== bs.length && !(as.length && bs.length)) {
      as.forEach((h) => touch(byNow, h));
      bs.forEach((h) => touch(byRedline, h));
    }
    out.push({ text: bs.length ? redText : nowText, s: sentenceAt(lo) });
    i = hi;
  }
  for (; i < o.length; i++) out.push({ text: o[i], s: sentenceAt(i) });

  const shared = [...byNow].filter((n) => byRedline.has(n)).sort((x, y) => x - y)
    .map((n) => out.filter((p) => p.s === n).map((p) => p.text).join("").trim());
  return { text: out.map((p) => p.text).join(""), conflicts, shared };
}
