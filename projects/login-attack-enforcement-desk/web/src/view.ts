import type { Finding, Mode } from "./types";

export const MODES: Mode[] = ["monitor", "challenge", "block"];

export const percent = (part: number, whole: number) => (whole ? `${((100 * part) / whole).toFixed(1)}%` : "0%");

export function queue(findings: Finding[]): Finding[] {
  const rank = (f: Finding) => (f.status === "closed" ? 3 : f.status === "new" ? 0 : f.days_late > 0 ? 1 : 2);
  return [...findings].sort((a, b) => rank(a) - rank(b) || b.days_late - a.days_late || a.id.localeCompare(b.id));
}

export function classes(findings: Finding[]): [string, number][] {
  const open = new Map<string, number>();
  for (const f of findings) if (f.status !== "closed") open.set(f.bug_class, (open.get(f.bug_class) ?? 0) + 1);
  return [...open].filter(([, n]) => n > 1).sort((a, b) => b[1] - a[1]);
}
