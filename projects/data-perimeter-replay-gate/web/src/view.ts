import type { Acceptance, Case, Group } from "./types";

export interface Line { mark: " " | "+" | "-"; text: string }

/** Line difference by longest common subsequence, with long unchanged stretches folded. */
export function diff(before: string, after: string, around = 2): Line[] {
  const a = before.split("\n"), b = after.split("\n");
  if (a.length * b.length > 4_000_000) return [{ mark: " ", text: "These versions are too long to compare here." }];
  const len = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const all: Line[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { all.push({ mark: " ", text: a[i] }); i++; j++; }
    else if (i < a.length && (j >= b.length || len[i + 1][j] >= len[i][j + 1])) all.push({ mark: "-", text: a[i++] });
    else all.push({ mark: "+", text: b[j++] });
  }
  const near = all.map((_, k) => all.slice(Math.max(0, k - around), k + around + 1).some((l) => l.mark !== " "));
  return all.flatMap((l, k) => (near[k] ? [l] : k > 0 && near[k - 1] ? [{ mark: " " as const, text: "..." }] : []));
}

export function pace(hours: number | null): string {
  if (hours === null) return "one run in this window";
  if (hours < 22) return `every ${Math.round(hours)} h`;
  const days = Math.round(hours / 24);
  if (days === 1) return "every day";
  if (days === 7) return "every week";
  return days >= 28 && days <= 31 ? "every month" : `every ${days} days`;
}

export const alarm = (g: Group): string =>
  g.on_failure === "silent" ? "Nobody is paged" : g.on_failure === "pages" ? "Pages on call" : "Nobody owns it";

export function headline(go: boolean, target: string): string {
  return go ? `Yes. It may go on ${target}.` : `No. Do not attach it to ${target} yet.`;
}

export const sign = (list: Acceptance[], next: Acceptance): Acceptance[] => [
  ...list.filter((a) => a.caller !== next.caller || a.actions.some((x) => !next.actions.includes(x))), next,
];

export const caseWord = (c: Case, theft: boolean): string =>
  c.unknown ? "Cannot tell" : theft ? (c.bad ? "Open" : "Closed") : c.bad ? "Fails" : "Works";
