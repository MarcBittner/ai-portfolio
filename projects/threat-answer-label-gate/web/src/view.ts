import type { AnswerCheck, Check, Finding, Overview, Scores, Side, Unread } from "./types";

export type Item = (Finding & { read: true }) | (Unread & { read: false });
export interface Piece { text: string; items: Item[] }
export type Tone = "critical" | "major" | "minor" | "agree" | "not_found" | "unread";

const RANK: Tone[] = ["critical", "major", "minor", "not_found", "agree", "unread"];

export function tone(item: Item): Tone {
  if (item.severity) return item.severity;
  if (!item.read) return item.ruling ? "agree" : "unread";
  if (item.ruling) return "agree";
  return item.verdict === "disagree" ? "minor" : item.verdict;
}

export const worst = (items: Item[]): Tone => RANK.find((t) => items.some((i) => tone(i) === t)) ?? "unread";

export const itemsOf = (a: AnswerCheck): Item[] =>
  [...a.findings.map((f) => ({ ...f, read: true as const })), ...a.unread.map((u) => ({ ...u, read: false as const }))];

/** Cuts the answer into plain text and marked passages. Claims that overlap share one passage. */
export function pieces(text: string, items: Item[]): Piece[] {
  // The server counts code points, JavaScript counts UTF-16 units.
  const chars = Array.from(text);
  const placed = items.filter((i) => i.start >= 0).sort((x, y) => x.start - y.start || y.end - x.end);
  const groups: { start: number; end: number; items: Item[] }[] = [];
  for (const i of placed) {
    const last = groups[groups.length - 1];
    if (last && i.start < last.end) {
      last.end = Math.max(last.end, i.end);
      last.items.push(i);
    } else groups.push({ start: i.start, end: i.end, items: [i] });
  }
  const out: Piece[] = [];
  let at = 0;
  for (const g of groups) {
    if (g.start > at) out.push({ text: chars.slice(at, g.start).join(""), items: [] });
    out.push({ text: chars.slice(g.start, g.end).join(""), items: g.items });
    at = g.end;
  }
  if (at < chars.length) out.push({ text: chars.slice(at).join(""), items: [] });
  return out;
}

export function highestAccuracy(a: AnswerCheck): number {
  return a.counts.critical ? 2 : a.counts.major ? 3 : a.counts.minor || a.counts.not_found ? 4 : 5;
}

export const startScores = (c: Check): Scores => ({
  A: { accuracy: highestAccuracy(c.answers.A), usefulness: 3 }, B: { accuracy: highestAccuracy(c.answers.B), usefulness: 3 },
});

/** What to show first: the most serious item, in answer A before answer B. */
export function firstItem(c: Check): string | null {
  const all = (["A", "B"] as Side[]).flatMap((s) => itemsOf(c.answers[s]));
  for (const t of RANK) {
    const hit = all.find((i) => tone(i) === t);
    if (hit) return hit.id;
  }
  return null;
}

export function sayDay(day: string): string {
  const d = new Date(`${day}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? day
    : d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export function dayOptions(o: Overview, extra: string[]): { day: string; text: string }[] {
  const days = [...new Set([...o.days, ...extra])].sort();
  return days.map((day) => {
    const what = [...new Set(o.rows.filter((r) => r.date === day).map((r) => (r.ref.startsWith("Known") ? "exploited list entry" : r.ref)))];
    const note = [...(day === o.newest ? ["newest"] : []), ...what.slice(0, 2)].join(", ");
    return { day, text: note ? `${sayDay(day)} (${note})` : sayDay(day) };
  }).reverse();
}

export const short = (text: string, n: number): string => (text.length > n ? `${text.slice(0, n - 1).trimEnd()}…` : text);
