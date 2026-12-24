export type Sure = "sure" | "rare" | "once";
export interface Confidence { level: Sure; days: number; gap: number | null; share: number; why: string }

/** `days` are day numbers with at least one use. Many calls on two days are still two days. */
export function sureOf(days: number[], calls: number, window: { start: number; end: number }): Confidence {
  const length = Math.round((window.end - window.start) / 86_400_000);
  const d = [...new Set(days)].sort((a, b) => a - b);
  const gaps = d.slice(1).map((x, i) => x - d[i]!).sort((a, b) => a - b);
  const mid = gaps.length ? (gaps[(gaps.length - 1) >> 1]! + gaps[gaps.length >> 1]!) / 2 : null;
  const base = { days: d.length, gap: mid, share: d.length / Math.max(1, length) };
  if (d.length <= 1) return { ...base, level: "once", why: calls > 1 ? `Seen on one day in ${length}.` : `Seen once in ${length} days.` };
  if (mid! > length / 3) return { ...base, level: "rare", why: `About every ${Math.round(mid!)} days, longer than a third of the window, so the window cannot prove it.` };
  if (d.length < 3) return { ...base, level: "rare", why: `Seen on two days in ${length}.` };
  return { ...base, level: "sure", why: `Seen on ${d.length} of ${length} days.` };
}
