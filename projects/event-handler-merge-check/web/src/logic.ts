import type { Report } from "./types";

export const num = (n: number) => n.toLocaleString("en-US");

export function verdict(r: Report): string {
  return r.merge ? `No wrong end in ${num(r.tried)} trials` : `Do not merge: ${num(r.wrong)} of ${num(r.tried)} trials end wrong`;
}

/** What a repair settles, row by row. */
export function moved(before: Report, after: Report) {
  return before.rows.flatMap((b, i) => {
    const a = after.rows[i];
    if (b.wrong === 0 && a.wrong === 0) return [];
    return [{ name: b.name, before: `${b.wrong} of ${b.tried}`, after: a.tried ? `${a.wrong} of ${a.tried}` : "none left to try", settled: a.wrong === 0 }];
  });
}

/** 3, 4, 5, 9 becomes "3 to 5, 9". */
export function ranges(lines: number[]): string {
  const out: [number, number][] = [];
  for (const n of lines) {
    const last = out[out.length - 1];
    if (last && n === last[1] + 1) last[1] = n;
    else out.push([n, n]);
  }
  return out.map(([a, b]) => (a === b ? `${a}` : `${a} to ${b}`)).join(", ");
}

export const gutter = (text: string) => text.split("\n").map((_, i) => i + 1).join("\n");
