const STOP = new Set(
  ("a an and are as at be been but by can could did do does for from had has have he her his how i if in into is it its " +
    "may me might my of on one or our out she should so some than that the their them then there these they this those to up " +
    "use used using was we were what when where which while who whom whose why will with would you your").split(" "),
);

/** A light stem: enough to match "pulls" with "pull" and "copies" with "copy". */
export function stem(word: string): string {
  let w = word.toLowerCase().replace(/['’]s?$/, "");
  if (w.length > 4 && w.endsWith("ies")) w = w.slice(0, -3) + "y";
  else if (w.length > 5 && /(ing|ely)$/.test(w)) w = w.slice(0, -3);
  else if (w.length > 4 && /(ed|es|ly)$/.test(w)) w = w.slice(0, -2);
  else if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) w = w.slice(0, -1);
  return w.length > 3 && w.endsWith("e") ? w.slice(0, -1) : w;
}

export function contentWords(text: string): Set<string> {
  const out = new Set<string>();
  for (const w of text.toLowerCase().match(/[\p{L}\p{N}]+(?:['’][\p{L}]+)?/gu) ?? []) if (!STOP.has(w)) out.add(stem(w));
  return out;
}

export function shared(a: string, b: string): number {
  const other = contentWords(b);
  return [...contentWords(a)].filter((w) => other.has(w)).length;
}

/** Share of the content words of `text` that also stand in `passage`. */
export function support(text: string, passage: string): number {
  const n = contentWords(text).size;
  return n ? shared(text, passage) / n : 0;
}

export function wordCount(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

/** Quote marks, dashes and spacing differ between tools; the words must not. */
export function normal(text: string): string {
  return text.replace(/[“”„"]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, "-").replace(/\s+/g, " ").trim().toLowerCase();
}

/** Sentences of one paragraph. A stop inside brackets, or before a small letter, does not end a sentence. */
export function sentences(text: string): string[] {
  const out: string[] = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "(" || c === "[") depth++;
    else if (c === ")" || c === "]") depth = Math.max(0, depth - 1);
    else if (depth === 0 && (c === "." || c === "!" || c === "?")) {
      let end = i + 1;
      while (end < text.length && /["'”’*_)\].!?]/.test(text[end])) end++;
      const gap = /^\s+(\S)/.exec(text.slice(end, end + 8));
      if (end >= text.length || (gap && !/\p{Ll}/u.test(gap[1]))) {
        out.push(text.slice(start, end).trim());
        start = end;
        i = end - 1;
      }
    }
  }
  if (text.slice(start).trim()) out.push(text.slice(start).trim());
  return out;
}

/** Flesch-Kincaid grade level, with syllables counted as groups of vowels. */
export function readingGrade(text: string): number {
  const words = text.match(/[A-Za-z']+/g) ?? [];
  const count = sentences(text).length;
  if (words.length < 30 || !count) return 0;
  let syllables = 0;
  for (const w of words) syllables += Math.max(1, (w.toLowerCase().replace(/e$/, "").match(/[aeiouy]+/g) ?? []).length);
  return 0.39 * (words.length / count) + 11.8 * (syllables / words.length) - 15.59;
}
