const SMALL: Record<string, number> = {};
"zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
  .split(" ").forEach((w, i) => (SMALL[w] = i));
"twenty thirty forty fifty sixty seventy eighty ninety".split(" ").forEach((w, i) => (SMALL[w] = 20 + i * 10));
const BIG: Record<string, number> = { hundred: 100, thousand: 1000, million: 1000000 };

const W = [...Object.keys(SMALL), ...Object.keys(BIG)].sort((a, b) => b.length - a.length).join("|");
const WORDS = String.raw`\b(?:${W})(?:(?:(?<=hundred|thousand|million)\s+and\s+|[\s-]+)(?:${W}))*\b`;
const DIGITS = String.raw`[£$€]?\d+(?:[.,]\d+)*\s?%?`;
/** A figure as contracts write it, words and digits together: "one hundred per cent (100%)". */
export const FIGURE = String.raw`${WORDS}(?:\s+per\s?cent)?\s*\(\s*${DIGITS}\s*\)|${WORDS}(?:\s+per\s?cent)?|[£$€]?\d+(?:[.,]\d+)*%?`;
const FIGURE_RE = new RegExp(FIGURE, "gi");
const WORDS_RE = new RegExp(WORDS, "i");

export function wordsToNumber(text: string): number {
  let total = 0;
  let part = 0;
  for (const w of text.toLowerCase().split(/[\s-]+/)) {
    if (w in SMALL) part += SMALL[w];
    else if (w === "hundred") part = (part || 1) * 100;
    else if (w in BIG) {
      total += (part || 1) * BIG[w];
      part = 0;
    }
  }
  return total + part;
}

export function numberToWords(n: number): string {
  const name = (v: number) => Object.keys(SMALL).find((k) => SMALL[k] === v)!;
  if (n < 20 || (n < 100 && n % 10 === 0)) return name(n);
  if (n < 100) return `${name(n - (n % 10))}-${name(n % 10)}`;
  if (n < 1000) return `${name(Math.floor(n / 100))} hundred${n % 100 ? ` and ${numberToWords(n % 100)}` : ""}`;
  return `${numberToWords(Math.floor(n / 1000))} thousand${n % 1000 ? ` ${n % 1000 < 100 ? "and " : ""}${numberToWords(n % 1000)}` : ""}`;
}

/** "1,250.50" -> 1250.5; "4,5" is left as 4.5 only when it cannot be a thousands group. */
function digits(raw: string): number {
  const t = raw.replace(/[^\d.,]/g, "").replace(/,(?=\d{3}(?:\D|$))/g, "").replace(",", ".");
  return Number.parseFloat(t);
}

export interface Figure {
  raw: string;
  value: number;
}

export function figures(text: string): Figure[] {
  const out: Figure[] = [];
  for (const m of text.replace(/⟦[\w-]+⟧/g, " ").matchAll(FIGURE_RE)) {
    const raw = m[0].trim();
    const d = /\d/.test(raw);
    // "one" alone is nearly always a pronoun ("one or more").
    if (!d && /^one$/i.test(raw)) continue;
    out.push({ raw, value: d ? digits(raw.slice(raw.search(/\d/))) : wordsToNumber(raw) });
  }
  return out;
}

/** Figures whose words and digits disagree: "sixty (30)". */
export function mismatches(text: string): string[] {
  return [...text.matchAll(FIGURE_RE)].map((m) => m[0].trim()).filter((raw) => {
    const w = WORDS_RE.exec(raw);
    return w && /\(\s*[£$€]?\d/.test(raw) && wordsToNumber(w[0]) !== digits(raw.slice(raw.indexOf("(")));
  });
}
