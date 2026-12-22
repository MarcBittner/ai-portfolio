import { BUBBLES, CAST, LIMITS, MOODS, SETTINGS, SHOTS, nameOf, type Comic } from "./model";

export class InvalidComic extends Error {}

const oneOf = <T extends string>(list: readonly T[], v: unknown, what: string): T => {
  if (typeof v === "string" && (list as readonly string[]).includes(v)) return v as T;
  throw new InvalidComic(`${what} must be one of: ${list.join(", ")}`);
};

const text = (v: unknown, max: number, what: string): string => {
  if (typeof v !== "string" || v.length > max) throw new InvalidComic(`${what} must be text of at most ${max} characters`);
  return v;
};

const list = (v: unknown, max: number, what: string): Record<string, unknown>[] => {
  if (!Array.isArray(v) || v.length > max || v.some((x) => !x || typeof x !== "object")) {
    throw new InvalidComic(`${what} must be a list of at most ${max}`);
  }
  return v as Record<string, unknown>[];
};

const ids = CAST.map((c) => c.id);

/** Rebuilds the document from known fields only, so nothing else a client sends is stored. */
export function parseComic(input: unknown): Comic {
  const doc = (input ?? {}) as Record<string, unknown>;
  const seen = new Set<string>();
  return {
    title: text(doc.title, LIMITS.title, "Title"),
    panels: list(doc.panels, LIMITS.panels, "Panels").map((p) => {
      const id = text(p.id, 40, "Panel id");
      if (!id || seen.has(id)) throw new InvalidComic("Panel ids must be unique");
      seen.add(id);
      return {
        id,
        shot: oneOf(SHOTS, p.shot, "Shot"),
        setting: oneOf(SETTINGS, p.setting, "Setting"),
        cast: list(p.cast, LIMITS.cast, "Cast").map((a) => ({ who: oneOf(ids, a.who, "Character"), mood: oneOf(MOODS, a.mood, "Mood") })),
        lines: list(p.lines, LIMITS.lines, "Lines").map((l) => ({
          who: oneOf(ids, l.who, "Speaker"),
          kind: oneOf(BUBBLES, l.kind, "Bubble"),
          text: text(l.text, LIMITS.text, "Line"),
        })),
      };
    }),
  };
}

export interface Issue { level: "error" | "warning"; panel: number; message: string }

export function review(comic: Comic): Issue[] {
  const issues: Issue[] = [];
  if (!comic.title.trim()) issues.push({ level: "error", panel: 0, message: "The episode needs a title." });
  if (!comic.panels.length) issues.push({ level: "error", panel: 0, message: "Add at least one panel." });
  comic.panels.forEach((p, i) => {
    const n = i + 1;
    const present = new Set(p.cast.map((a) => a.who));
    if (present.size < p.cast.length) issues.push({ level: "error", panel: n, message: `Panel ${n}: the same character is placed twice.` });
    if (!p.cast.length && !p.lines.length) issues.push({ level: "warning", panel: n, message: `Panel ${n}: empty scenery shot.` });
    for (const line of p.lines) {
      if (!line.text.trim()) issues.push({ level: "error", panel: n, message: `Panel ${n}: ${nameOf(line.who)} has an empty bubble.` });
      if (!present.has(line.who)) issues.push({ level: "error", panel: n, message: `Panel ${n}: ${nameOf(line.who)} speaks but is not in the shot.` });
      if (line.text.length > LIMITS.readable) issues.push({ level: "warning", panel: n, message: `Panel ${n}: a ${line.text.length} character bubble is hard to read on a phone.` });
    }
  });
  return issues;
}
