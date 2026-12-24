import type { Change, Checked } from "./types";

export const times = (n: number, word: string) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;

export function verdict(c: Checked): { broken: boolean; title: string; detail: string } {
  const n = c.failures.length;
  const one = c.failures.filter((f) => f.faults === 1).length;
  const played = `Played every order of up to ${times(c.faults, "fault")}: ${times(c.states, "different situation")}.`;
  if (!n) return { broken: false, title: `This ${c.one} holds. No order of up to ${times(c.faults, "fault")} breaks it.`, detail: played };
  const cheap = one === n ? "each of them needs only one fault" : one ? `${one} of them ${one === 1 ? "needs" : "need"} only one fault` : `each needs ${c.failures[0].faults} faults or more`;
  return { broken: true, title: `This ${c.one} can break in ${times(n, "way")}.`, detail: n === 1 && one ? `It needs only one fault. ${played}` : `${cheap[0].toUpperCase()}${cheap.slice(1)}. ${played}` };
}

/** Lines of the new text, with those that are new or changed marked. */
export function changedLines(before: string, after: string): { line: string; is: "same" | "new" | "old" }[] {
  const a = before.split("\n"), b = after.split("\n");
  const long = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--)
    long[i][j] = a[i] === b[j] ? long[i + 1][j + 1] + 1 : Math.max(long[i + 1][j], long[i][j + 1]);
  const out: { line: string; is: "same" | "new" | "old" }[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ line: b[j], is: "same" }); i++; j++; }
    else if (i < a.length && (j >= b.length || long[i + 1][j] >= long[i][j + 1])) out.push({ line: a[i++], is: "old" });
    else out.push({ line: b[j++], is: "new" });
  }
  return out;
}

export function byOwner(changes: Change[]): [string, Change[]][] {
  const out = new Map<string, Change[]>();
  for (const c of [...changes].sort((x, y) => Number(x.ours) - Number(y.ours))) out.set(c.owner, [...(out.get(c.owner) ?? []), c]);
  return [...out];
}

export function requests(workflow: string, changes: Change[]): string {
  return byOwner(changes).map(([owner, list]) => [
    `${owner}: ${times(list.length, "change")} for "${workflow}"`,
    ...list.map((c, n) => [
      `${n + 1}. ${c.ask}`,
      `   Without it: ${c.why}.`,
      ...c.drill.map((d, k) => `   ${k ? "      " : "Drill:"} ${d}`),
      `   Then check: ${c.proof}.`,
    ].join("\n")),
  ].join("\n")).join("\n\n");
}
