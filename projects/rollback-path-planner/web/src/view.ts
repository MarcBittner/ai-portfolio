import type { Files, Problem, Rehearsal, Settings, Step } from "./types";

export const move = <T,>(list: T[], from: number, by: number): T[] => {
  const to = from + by;
  if (to < 0 || to >= list.length) return list;
  const out = [...list];
  out.splice(to, 0, ...out.splice(from, 1));
  return out;
};

/** Upload names carry no folder, but every expected file has its own name. */
export const placeFor = (name: string, paths: string[]): string | null =>
  paths.find((p) => p === name || p.split("/").pop() === name.split("/").pop()) ?? null;

export const addUploads = (files: Files, given: { name: string; text: string }[], paths: string[]) => {
  const next = { ...files };
  const strangers: string[] = [];
  const placed: string[] = [];
  for (const g of given) {
    const at = placeFor(g.name, paths);
    if (at) { next[at] = g.text; placed.push(at); } else strangers.push(g.name);
  }
  return { files: next, placed, strangers };
};

export const minutes = (m: number): string => `${Math.round(m)} min`;

export const safeLine = (r: Rehearsal): string =>
  `No step breaks anything. ${r.rolled_back ? "The old release is back" : "Errors stop"} after ${minutes(r.minutes)}`
  + (Math.round(r.total_minutes) > Math.round(r.minutes) ? `, all done after ${minutes(r.total_minutes)}.` : ".");

const KEY = "rollback-path";
type Kept = { files: Files; settings: Settings };

/** Session storage belongs to this tab, so a reload keeps pasted files and closing the tab removes them. */
export const keep = (k: Kept): void => {
  try { sessionStorage.setItem(KEY, JSON.stringify(k)); } catch { /* no storage: the page works, a reload shows the sample */ }
};
export const kept = (): Kept | null => {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Kept | null; } catch { return null; }
};

export const fresh = (s: Step): Problem[] => s.problems.filter((p) => p.new);
export const still = (s: Step): Problem[] => s.problems.filter((p) => !p.new && !p.before && p.level === "broken");

export const who = (p: Problem): string =>
  p.where === "start" ? `${p.service} cannot start`
    : p.release ? `${p.release === "previous" ? "Old" : "Running"} ${p.service}: ${p.where}`
      : p.line ? `${p.where}, line ${p.line}` : p.layer;

export const says = (p: Problem): string => (p.code && p.layer === "Database" ? `${p.code} ${p.text}` : p.text);

export const label = (s: Step): string => {
  const count = s.problems.filter((p) => p.level === "broken" && !p.before).length;
  if (s.status === "skipped") return "Left out";
  if (count) return `${count} failing`;
  return s.status === "look" ? "Look first" : "Clean";
};
