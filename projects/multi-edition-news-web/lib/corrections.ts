import { ARTICLES } from "./content";

export interface Correction {
  at: string;
  note: string;
}

// Visitors pick from this list; a public demo takes no free text.
export const CORRECTION_NOTES = [
  "An earlier version misstated the day the change takes effect.",
  "A figure in an earlier version has been revised by the source.",
  "An earlier version misspelled a name.",
] as const;

const MAX_PER_ARTICLE = 3;

// Route handlers and pages are bundled separately, so the log hangs off globalThis.
const globalStore = globalThis as typeof globalThis & { __corrections?: Map<string, Correction[]> };
const store = (globalStore.__corrections ??= new Map<string, Correction[]>());

export function correctionsFor(slug: string): Correction[] {
  return store.get(slug) ?? [];
}

export function addCorrection(slug: string, noteIndex: number, now = new Date()): Correction[] {
  if (!ARTICLES.some((a) => a.slug === slug)) throw new Error("unknown article");
  const note = CORRECTION_NOTES[noteIndex];
  if (!note) throw new Error("unknown correction note");
  const next = [...correctionsFor(slug), { at: now.toISOString(), note }].slice(-MAX_PER_ARTICLE);
  store.set(slug, next);
  return next;
}
