import type { Files, Fix, Replay, Step } from "./types";

export const num = (n: number) => n.toLocaleString("en-GB");
export const short = (t: string) => t.slice(0, 5);

export interface DiffLine { file: string; kind: "+" | "-"; text: string }

/** Changed lines per file, by longest common subsequence. Large files are compared without the common ends. */
export function diff(before: Files, after: Files): DiffLine[] {
  const out: DiffLine[] = [];
  for (const file of [...new Set([...Object.keys(before), ...Object.keys(after)])].sort()) {
    const old = file in before ? before[file].split("\n") : [];
    const now = file in after ? after[file].split("\n") : [];
    while (old.length && now.length && old[0] === now[0]) { old.shift(); now.shift(); }
    while (old.length && now.length && old.at(-1) === now.at(-1)) { old.pop(); now.pop(); }
    if (old.length * now.length > 1_000_000) {
      out.push({ file, kind: "-", text: `${old.length} lines` }, { file, kind: "+", text: `${now.length} other lines` });
      continue;
    }
    const best = Array.from({ length: old.length + 1 }, () => new Uint16Array(now.length + 1));
    for (let i = old.length - 1; i >= 0; i--)
      for (let j = now.length - 1; j >= 0; j--)
        best[i][j] = old[i] === now[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
    let i = 0, j = 0;
    while (i < old.length || j < now.length) {
      if (i < old.length && j < now.length && old[i] === now[j]) { i++; j++; }
      else if (i < old.length && (j === now.length || best[i + 1][j] >= best[i][j + 1]))
        out.push({ file, kind: "-", text: old[i++] });
      else out.push({ file, kind: "+", text: now[j++] });
    }
  }
  return out;
}

export const minutes = (t: string) => {
  const [h, m, s = 0] = t.split(":").map(Number);
  return h * 60 + m + s / 60;
};
export const clock = (m: number) =>
  `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.floor(m % 60)).padStart(2, "0")}`;

/** The first hands on the keyboard, 13 minutes after the first refusal, or the middle of the replay without one. */
export function answerTime(r: Replay): string {
  const end = minutes(r.times[r.times.length - 1]);
  const at = r.first_refused ? Math.floor(minutes(r.first_refused)) + 13 : (minutes(r.times[0]) + end) / 2;
  return clock(Math.min(at, end - 4));
}

export interface Plan { name: string; steps: Step[] }

export function plans(fixes: Fix[], at: string, canRevert: boolean): Plan[] {
  const can = (id: string) => fixes.some((f) => f.id === id && f.files && !f.why_not);
  const later = clock(minutes(at) + 3);
  const all: Plan[] = [];
  if (can("pool")) all.push({ name: "Shrink the pool at once", steps: [{ at, fix: "pool" }] });
  if (canRevert) all.push({ name: "Revert the change", steps: [{ at, fix: "revert" }] });
  if (can("cap") && can("pooler"))
    all.push({ name: "Cap first, then the pooler", steps: [{ at, fix: "cap" }, { at: later, fix: "pooler" }] });
  return all;
}

const SLOTS = 8;
/** One colour per name for as long as the page is open, so a fix never repaints the others. */
const known: string[] = [];
export function colour(name: string): string {
  let i = known.indexOf(name);
  if (i < 0) i = known.push(name) - 1;
  return i < SLOTS ? `var(--s${i + 1})` : "var(--muted)";
}

export function stack(series: number[][]): number[][] {
  const total = new Array(series[0]?.length ?? 0).fill(0);
  return series.map((s) => s.map((v, i) => (total[i] += v)));
}

export function niceTop(max: number): { top: number; step: number } {
  const raw = Math.max(max, 1) / 4;
  const unit = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * unit).find((s) => s >= raw && (s >= 1 || s === 1)) ?? 1;
  return { top: Math.ceil(Math.max(max, 1) / step) * step, step };
}
