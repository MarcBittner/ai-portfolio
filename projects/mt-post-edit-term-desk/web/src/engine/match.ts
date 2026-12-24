import { escape, fold, isEastAsian } from "./text";
import type { Form, Locale } from "./types";

export interface Hit {
  key: string;
  form: Form;
  /** The whole word, compound parts included. */
  start: number;
  end: number;
  /** The part that is the glossary word itself. */
  core: number;
  coreEnd: number;
}

const letter = "[\\p{L}\\d]";

/** One word with the endings its language puts on it. */
function inflected(word: string, locale: Locale): string {
  if (word.length <= 3 || !/^[\p{L}-]+$/u.test(word)) return `${escape(word)}s?`;
  if (locale === "de-DE") return `${escape(word.replace(/(e|er|es|en|em)$/, (e) => (word.length - e.length > 3 ? "" : e)))}(?:e|er|ern|es|en|em|s|n)?`;
  if (locale === "fr-FR") return `${escape(word.replace(/e$/, ""))}(?:e|es|s|x)?`;
  if (locale === "es-ES") return `${escape(word.replace(/[aeo]$/, ""))}(?:a|e|o|as|es|os|s)?`;
  return `${escape(word.replace(/[aeio]$/, ""))}(?:a|e|i|o|he|hi)?`;
}

/** `probes` are plain pieces of the word; a text without any of them cannot match, which spares the pattern. */
interface Pattern { key: string; probes: string[]; re: RegExp }
const cache = new Map<string, Pattern>();
function pattern(form: Form, locale: Locale): Pattern {
  const id = `${locale}\n${form.base}\n${form.plural ?? ""}`;
  const known = cache.get(id);
  if (known) return known;
  const all = [form.plural, form.base].filter((x): x is string => !!x).map(fold);
  let re: string;
  if (isEastAsian(locale)) re = `(?<core>${all.map((w) => w.split(" ").map(escape).join(" ?")).join("|")})`;
  else if (locale === "de-DE" && all.every((w) => !w.includes(" ") && w.length >= 5)) {
    // German joins words: Sicherheitsschulung, Trainingslauf.
    re = `(?<!${letter})(?<pre>[\\p{L}\\d-]*?)(?<core>${all.map(escape).join("|")})[\\p{L}\\d-]*`;
  } else {
    const phrase = (w: string) => w.split(" ").map((p) => inflected(p, locale)).join(" +");
    re = `(?<!${letter})(?<core>${all.map(phrase).join("|")})(?!${letter})`;
  }
  if (cache.size > 20000) cache.clear();
  const probes = all.map((w) => w.split(" ")[0]).map((w) => (isEastAsian(locale) ? w : w.slice(0, Math.max(3, w.length - 2))));
  const made = { key: fold(form.base), probes, re: new RegExp(re, "gu") };
  cache.set(id, made);
  return made;
}

/** Finds every form in the text. Where two overlap, the longer glossary word wins: KI-Sicherheit is not Sicherheit. */
export function findForms(text: string, forms: Form[], locale: Locale): Hit[] {
  const low = fold(text);
  const hits: Hit[] = [];
  const seen = new Set<string>();
  for (const form of forms) {
    const { key, probes, re } = pattern(form, locale);
    if (seen.has(key) || !probes.some((p) => low.includes(p))) continue;
    seen.add(key);
    for (const m of low.matchAll(re)) {
      const core = m.index + (m.groups!.pre?.length ?? 0);
      hits.push({ key, form, start: m.index, end: m.index + m[0].length, core, coreEnd: core + m.groups!.core.length });
    }
  }
  // "costo" and "coste" share a stem, so on equal length the exact spelling decides.
  const exact = (h: Hit) => [h.form.base, h.form.plural].some((w) => w && fold(w) === low.slice(h.core, h.coreEnd)) ? 0 : 1;
  hits.sort((a, b) => b.key.length - a.key.length || exact(a) - exact(b) || a.core - b.core);
  const kept: Hit[] = [];
  for (const h of hits) if (!kept.some((k) => h.core < k.coreEnd && k.core < h.coreEnd)) kept.push(h);
  return kept.sort((a, b) => a.core - b.core);
}

const terms = new Map<string, { probe: string; re: RegExp }>();
function termPattern(term: string) {
  const known = terms.get(term);
  if (known) return known;
  const t = fold(term);
  const last = /[^aeiou]y$/.test(t) ? `${escape(t.slice(0, -1))}(?:y|ies)` : `${escape(t)}(?:s|es)?`;
  const made = {
    probe: t.split(/[- ]/)[0].replace(/y$/, ""),
    re: new RegExp(`(?<!${letter})${last.replace(/[- ]/g, "[ -]")}(?!${letter})`, "gu"),
  };
  if (terms.size > 20000) terms.clear();
  terms.set(term, made);
  return made;
}

/** English source terms with their plural; the longest term wins. */
export function findTerms(source: string, wanted: string[]): { term: string; start: number; end: number }[] {
  const low = fold(source);
  const hits: { term: string; start: number; end: number }[] = [];
  for (const term of wanted) {
    const { probe, re } = termPattern(term);
    if (low.includes(probe)) for (const m of low.matchAll(re)) hits.push({ term, start: m.index, end: m.index + m[0].length });
  }
  hits.sort((a, b) => b.end - b.start - (a.end - a.start) || a.start - b.start);
  const kept: typeof hits = [];
  for (const h of hits) if (!kept.some((k) => h.start < k.end && k.start < h.end)) kept.push(h);
  return kept.sort((a, b) => a.start - b.start);
}
