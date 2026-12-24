import { fold, isEastAsian } from "./text";
import type { Form, Gender, Locale } from "./types";

export interface Swap { text: string; change: string; note: string }
interface Span { start: number; end: number; core?: number }
interface Lead { text: string; note: string }

const CHECK_ARTICLE = "Check the article before the new word.";
const keepCase = (from: string, to: string) => (/^\p{Lu}/u.test(from) ? to.charAt(0).toUpperCase() + to.slice(1) : to);

/* German: the article shows gender and case together, so some changes have one answer and some do not. */
const DE: Record<string, Record<string, string>> = {
  nf: { das: "die", dem: "der", des: "der", im: "in der", zum: "zur", vom: "von der", am: "an der", beim: "bei der", ins: "in die", ans: "an die" },
  mf: { der: "die", den: "die", dem: "der", des: "der", im: "in der", zum: "zur", vom: "von der", am: "an der", beim: "bei der" },
  mn: { der: "das", den: "das", dem: "dem", des: "des" },
  nm: { dem: "dem", des: "des", im: "im", zum: "zum", vom: "vom", am: "am", beim: "beim" },
  fn: { die: "das", zur: "zum" },
  fm: { zur: "zum" },
};
const DE_ENDINGS: Record<string, Record<string, string>> = {
  nf: { "": "e", em: "er", es: "er" }, mf: { "": "e", en: "e", em: "er", es: "er" },
  mn: { "": "", en: "", em: "em", es: "es" }, nm: { em: "em", es: "es" }, fn: { e: "" }, fm: {},
};
const DE_STEMS = /^(ein|kein|mein|dein|sein|ihr|unser|euer|eur)(e[mnrs]?|)$/;

function germanLead(before: string, from: Gender, to: Gender): Lead {
  const m = before.match(/(\p{L}+)(\s+)$/u);
  if (!m || from === to) return { text: before, note: "" };
  const word = m[1].toLowerCase();
  const pair = from + to;
  const stem = word.match(DE_STEMS);
  let next: string | undefined;
  if (stem) {
    const end = DE_ENDINGS[pair][stem[2]];
    if (end !== undefined) next = stem[1] + end;
  } else next = DE[pair][word];
  if (next !== undefined) return { text: before.slice(0, m.index) + keepCase(m[1], next) + m[2], note: "" };
  const known = stem || /^(der|die|das|den|dem|des|dies\w*|jed\w*|welch\w*)$/.test(word);
  const adjective = /^\p{Ll}\p{L}{2,}(e|er|es|en|em)$/u.test(m[1]);
  return { text: before, note: known ? CHECK_ARTICLE : adjective ? `Check the ending of “${m[1]}”.` : "" };
}

const ES: [string, string][] = [
  ["del", "de la"], ["al", "a la"], ["el", "la"], ["un", "una"], ["este", "esta"], ["ese", "esa"], ["aquel", "aquella"],
  ["nuestro", "nuestra"], ["los", "las"], ["unos", "unas"], ["estos", "estas"], ["esos", "esas"], ["nuestros", "nuestras"], ["ningún", "ninguna"],
];
function spanishLead(before: string, from: Gender, to: Gender): Lead {
  if (from === to) return { text: before, note: "" };
  for (const [m, f] of ES) {
    const [a, b] = from === "m" ? [m, f] : [f, m];
    const hit = before.match(new RegExp(`(?<!\\p{L})(${a})(\\s+)$`, "iu"));
    if (hit) return { text: before.slice(0, hit.index) + keepCase(hit[1], b) + hit[2], note: "" };
  }
  return { text: before, note: "" };
}

const vowelFirst = (w: string) => /^[aeiouyhœæ]/.test(fold(w));
const FR: [RegExp, (vowel: boolean, g: Gender) => string][] = [
  [/(de l'|de la |du )$/i, (v, g) => (v ? "de l'" : g === "f" ? "de la " : "du ")],
  [/(à l'|à la |au )$/i, (v, g) => (v ? "à l'" : g === "f" ? "à la " : "au ")],
  [/(l'|le |la )$/i, (v, g) => (v ? "l'" : g === "f" ? "la " : "le ")],
  [/(une? )$/i, (_, g) => (g === "f" ? "une " : "un ")],
  [/(cette |cet |ce )$/i, (v, g) => (g === "f" ? "cette " : v ? "cet " : "ce ")],
  [/(d'|de )$/i, (v) => (v ? "d'" : "de ")],
];
function frenchLead(before: string, to: Gender | undefined, next: string): Lead {
  const flat = before.replace(/’/g, "'").replace(/[\u00a0\u202f]/g, " ");
  for (const [i, [re, make]] of FR.entries()) {
    const m = flat.match(new RegExp(`(?<!\\p{L})${re.source}`, "iu"));
    if (!m) continue;
    if (!to && i < 5) return { text: before, note: CHECK_ARTICLE };
    return { text: before.slice(0, m.index) + keepCase(m[1], make(vowelFirst(next), to ?? "m")), note: "" };
  }
  return { text: before, note: "" };
}

const IT_PREP: Record<string, string> = { "": "", de: "de", a: "a", da: "da", ne: "ne", su: "su" };
function italianArticle(prep: string, g: Gender, plural: boolean, next: string): string {
  const w = fold(next);
  const vowel = /^[aeiou]/.test(w);
  const hard = /^(z|s[^aeiou]|gn|ps|pn|x|y)/.test(w);
  if (plural) {
    if (g === "f") return prep ? `${prep}lle ` : "le ";
    const gli = vowel || hard;
    return prep ? `${prep}${gli ? "gli" : "i"} ` : gli ? "gli " : "i ";
  }
  if (vowel) return prep ? `${prep}ll'` : "l'";
  if (g === "f") return prep ? `${prep}lla ` : "la ";
  if (hard) return prep ? `${prep}llo ` : "lo ";
  return prep ? `${prep}l ` : "il ";
}
function italianLead(before: string, to: Gender | undefined, next: string): Lead {
  const flat = before.replace(/’/g, "'");
  const m = flat.match(/(?<!\p{L})(?:(de|a|da|ne|su)(l |ll'|llo |lla |lle |gli |i )|(il |lo |l'|la |le |gli |i ))$/iu);
  if (m) {
    if (!to) return { text: before, note: CHECK_ARTICLE };
    const plural = /(lle |le |gli |i )$/i.test(m[0]);
    const prep = IT_PREP[(m[1] ?? "").toLowerCase()];
    return { text: before.slice(0, m.index) + keepCase(m[0], italianArticle(prep, to, plural, next)), note: "" };
  }
  const un = flat.match(/(?<!\p{L})(un'|una |uno |un )$/iu);
  if (un && to) {
    const w = fold(next);
    const art = to === "f" ? (/^[aeiou]/.test(w) ? "un'" : "una ") : /^(z|s[^aeiou]|gn|ps|pn|x|y)/.test(w) ? "uno " : "un ";
    return { text: before.slice(0, un.index) + keepCase(un[1], art), note: "" };
  }
  return { text: before, note: "" };
}

/* Korean: [after a consonant, after a vowel]. */
const PARTICLES: [string, string][] = [["으로", "로"], ["은", "는"], ["이", "가"], ["을", "를"], ["과", "와"]];
function koreanTail(after: string, word: string): Lead {
  const m = after.match(/^(으로|로|은|는|이|가|을|를|과|와)(?![가-힣])/);
  if (!m) return { text: after, note: "" };
  const last = word.charCodeAt(word.length - 1) - 0xac00;
  if (last < 0 || last > 11171) return { text: after, note: "Check the particle after the new word." };
  const [closed, open] = PARTICLES.find((p) => p.includes(m[1]))!;
  const tail = last % 28;
  const next = tail === 0 || (closed === "으로" && tail === 8) ? open : closed;
  return { text: next + after.slice(m[1].length), note: "" };
}

const LINKING_S = /(ung|heit|keit|schaft|tät|ion|ing|ling|tum)$/;
const NOUN_ENDING = /^(e|en|er|ern|es|s|n|nen|se)?$/;

/** Puts `to` where `from` stands, and changes the article, the compound joint or the particle with it. */
export function swapWord(text: string, span: Span, from: Form, to: Form, locale: Locale): Swap {
  const word = text.slice(span.start, span.end);
  let before = text.slice(0, span.start);
  let after = text.slice(span.end);
  let next: string;
  let note = "";

  if (isEastAsian(locale)) {
    next = to.base;
    if (locale === "ko-KR") ({ text: after, note } = koreanTail(after, next));
  } else if (locale === "de-DE") {
    const base = fold(from.base);
    const at = span.core !== undefined ? span.core - span.start : Math.max(0, fold(word).indexOf(base));
    const pre = word.slice(0, at);
    const matched = fold(word).startsWith(base, at) ? base.length : word.length - at;
    const post = word.slice(at + matched);
    const lead = before.match(/(\p{L}+)\s+$/u)?.[1].toLowerCase() ?? "";
    const plural = !!from.plural && from.plural !== from.base && fold(word).endsWith(fold(from.plural)) && !/^(des|\w*eines|ihres)$/.test(lead);
    if (NOUN_ENDING.test(post)) {
      next = plural ? to.plural ?? to.base : to.base;
      if (plural && !to.plural) note = "Check the plural.";
      if (!plural && from.gender && to.gender) {
        const r = germanLead(before, from.gender, to.gender);
        before = r.text;
        note = r.note;
      }
    } else {
      const joint = LINKING_S.test(from.base) && post.startsWith("s") ? post.slice(1) : post;
      const words = to.base.replace(/ /g, "-");
      const tail = joint.replace(/^-/, "");
      next = LINKING_S.test(to.base) && !to.base.includes(" ")
        ? words + (post.startsWith("-") ? "-" : "s") + tail
        : `${words}-${tail.charAt(0).toUpperCase()}${tail.slice(1)}`;
    }
    if (pre) next = /^\p{Lu}[\p{Lu}-]/u.test(next) ? `${pre.replace(/-$/, "")}-${next}` : pre.endsWith("-") ? pre + next : pre + next.charAt(0).toLowerCase() + next.slice(1);
  } else {
    const plural = from.plural === from.base
      ? /(?<!\p{L})(les|des|aux|ces|i|gli|le|dei|degli|delle|ai|agli|alle|nei|negli|nelle|dai|dagli|sui)\s+$/iu.test(before)
      : !!from.plural && fold(word) === fold(from.plural);
    next = plural ? to.plural ?? to.base : to.base;
    if (plural && !to.plural) note = "Check the plural.";
    let lead: Lead = { text: before, note: "" };
    if (locale === "es-ES" && from.gender && to.gender) lead = spanishLead(before, from.gender, to.gender);
    if (locale === "fr-FR" && !plural) lead = frenchLead(before, to.gender, next);
    if (locale === "it-IT") lead = italianLead(before, to.gender, next);
    if (lead.text === before) next = keepCase(word, next);
    before = lead.text;
    note ||= lead.note;
  }

  const old = text.slice(0, span.start);
  let same = 0;
  while (same < Math.min(old.length, before.length) && old[same] === before[same]) same++;
  while (same > 0 && /[\p{L}']/u.test(old[same - 1])) same--;
  if (before === old) same = old.length;
  const oldTail = text.length - span.end;
  const cut = (t: string, tail: string) => t.slice(same, t.length - tail.length + (tail.match(/^[가-힣]{0,2}(?![가-힣])/)?.[0].length ?? 0));
  const result = before + next + after;
  const change = `“${cut(text, text.slice(text.length - oldTail))}” to “${cut(result, after)}”`;
  return { text: result, change, note };
}
