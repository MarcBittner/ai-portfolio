import type { Draft, Result } from "./types";

export const EMPTY: Draft = {
  module: "module", current_version: "1.0.0", version: "1.1.0", current: {}, candidate: {}, workspaces: [],
};

/** Adds text to the end of a file, with one blank line before it. */
export const append = (file: string | undefined, text: string) =>
  file?.trim() ? `${file.trimEnd()}\n\n${text}` : text;

export function addModuleMoves(draft: Draft, result: Result): Draft {
  return { ...draft, candidate: { ...draft.candidate, "moved.tf": append(draft.candidate["moved.tf"], result.fix.module) } };
}

export function addWorkspaceMoves(draft: Draft, result: Result): Draft {
  return {
    ...draft,
    workspaces: draft.workspaces.map((w) =>
      result.fix.workspaces[w.name] ? { ...w, main: append(w.main, result.fix.workspaces[w.name]) } : w),
  };
}

/** Objects destroyed or replaced over all workspaces. */
export const goneWhereTaken = (result: Result) =>
  result.workspaces.reduce((n, w) => n + (w.counts.delete ?? 0) + (w.counts.replace ?? 0), 0);

/** A name the server accepts. Phones and browsers save copies as "main (1).tf". */
export const fileName = (name: string) => name.replace(/[^\w.-]+/g, "-");

export const isVersion = (text: string) => /^\d+\.\d+\.\d+$/.test(text);

export function nextMinor(version: string): string {
  const [major, minor] = version.split(".").map(Number);
  return `${major}.${minor + 1}.0`;
}

export const ready = (d: Draft) => Object.keys(d.current).length > 0 && Object.keys(d.candidate).length > 0;

export interface DiffLine { sign: " " | "+" | "-"; text: string }

/** A line diff by longest common subsequence. Files too long for that are shown as replaced. */
export function diff(before: string, after: string): DiffLine[] {
  const a = before ? before.trimEnd().split("\n") : [];
  const b = after ? after.trimEnd().split("\n") : [];
  if (a.length * b.length > 1_000_000) {
    return [...a.map((text) => ({ sign: "-" as const, text })), ...b.map((text) => ({ sign: "+" as const, text }))];
  }
  const best = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      best[i][j] = a[i] === b[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
    }
  }
  const out: DiffLine[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ sign: " ", text: a[i] }); i++; j++; }
    else if (i < a.length && (j >= b.length || best[i + 1][j] >= best[i][j + 1])) out.push({ sign: "-", text: a[i++] });
    else out.push({ sign: "+", text: b[j++] });
  }
  return out;
}

/** Keeps changed lines and two lines around them. A gap becomes null. */
export function hunks(lines: DiffLine[], around = 2): (DiffLine | null)[] {
  const keep = lines.map((_, i) => lines.slice(Math.max(0, i - around), i + around + 1).some((l) => l.sign !== " "));
  const out: (DiffLine | null)[] = [];
  lines.forEach((line, i) => {
    if (keep[i]) out.push(line);
    else if (out.length > 0 && out[out.length - 1] !== null) out.push(null);
  });
  if (out[out.length - 1] === null) out.pop();
  return out;
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
