import { fold, isEastAsian, LANGUAGE, withoutNames } from "./text";
import type { Locale } from "./types";

export interface NumberFound {
  /** null when the locale has no such notation, for example 1.5 in German. */
  value: number | null;
  /** What an English reader would take it for. */
  english: number;
  text: string;
  start: number;
  end: number;
  scale: string;
  /** 1.2M in a price: some translators copy the letter, some write the word. */
  also?: number;
}

type Scales = [string, number][];
const EN: Scales = [["thousand", 1e3], ["million", 1e6], ["billion", 1e9], ["trillion", 1e12]];
// Longest first: "mil millones" before "mil". Short forms count too: Mio., Mrd., mld, and M or Md before a currency sign.
const SCALES: Record<Locale, Scales> = {
  "de-DE": [["tausend", 1e3], ["millionen", 1e6], ["million", 1e6], ["milliarden", 1e9], ["milliarde", 1e9], ["billionen", 1e12], ["billion", 1e12], ["trillionen", 1e18], ["trillion", 1e18], ["mio", 1e6], ["mrd", 1e9]],
  "es-ES": [["mil millones", 1e9], ["millones", 1e6], ["millon", 1e6], ["billones", 1e12], ["billon", 1e12], ["trillones", 1e18], ["trillon", 1e18], ["mil", 1e3], ["m", 1e6]],
  "fr-FR": [["mille", 1e3], ["millions", 1e6], ["million", 1e6], ["milliards", 1e9], ["milliard", 1e9], ["billions", 1e12], ["billion", 1e12], ["trillions", 1e18], ["trillion", 1e18], ["md", 1e9], ["m", 1e6]],
  "it-IT": [["mila", 1e3], ["milioni", 1e6], ["milione", 1e6], ["miliardi", 1e9], ["miliardo", 1e9], ["bilioni", 1e12], ["bilione", 1e12], ["trilioni", 1e18], ["trilione", 1e18], ["mln", 1e6], ["mld", 1e9]],
  "ja-JP": [["千万", 1e7], ["百万", 1e6], ["兆", 1e12], ["億", 1e8], ["万", 1e4], ["千", 1e3]],
  "ko-KR": [["천만", 1e7], ["백만", 1e6], ["조", 1e12], ["억", 1e8], ["만", 1e4], ["천", 1e3]],
};
const NAMED: Partial<Record<Locale, Record<number, [string, string]>>> = {
  "de-DE": { 1e6: ["Million", "Millionen"], 1e9: ["Milliarde", "Milliarden"], 1e12: ["Billion", "Billionen"] },
  "es-ES": { 1e6: ["millón", "millones"], 1e9: ["mil millones", "mil millones"], 1e12: ["billón", "billones"] },
  "fr-FR": { 1e6: ["million", "millions"], 1e9: ["milliard", "milliards"], 1e12: ["billion", "billions"] },
  "it-IT": { 1e6: ["milione", "milioni"], 1e9: ["miliardo", "miliardi"], 1e12: ["bilione", "bilioni"] },
};

const exact = (n: number) => Number(n.toPrecision(12));
const english = (t: string) => Number(t.replace(/,(?=\d{3}(?!\d))/g, "").replace(",", "."));
const START = "(?<![A-Za-z][-_.]?)(?<!\\d)(?<!\\d[.,])";

export function readNumbers(raw: string, locale: Locale | "en"): NumberFound[] {
  const text = fold(withoutNames(raw));
  const out: NumberFound[] = [];
  const add = (m: { index: number; 0: string }, value: number | null, en: number, scale: string) =>
    out.push({ value: value === null ? null : exact(value), english: exact(en), text: raw.slice(m.index, m.index + m[0].length), start: m.index, end: m.index + m[0].length, scale });

  if (locale === "ja-JP" || locale === "ko-KR") {
    const scales = SCALES[locale];
    const part = `\\d[\\d,]*(?:\\.\\d+)?(?:${scales.map(([w]) => w).join("|")})?`;
    for (const m of text.matchAll(new RegExp(`${START}(?:${part})(?: ?(?<=[^\\d.,] ?)${part})*`, "g"))) {
      let sum = 0;
      for (const p of m[0].matchAll(new RegExp(`(\\d[\\d,]*(?:\\.\\d+)?)(\\D*)`, "g"))) {
        const scale = scales.find(([w]) => w === p[2].trim());
        sum += english(p[1].replace(/,$/, "")) * (scale?.[1] ?? 1);
      }
      add(m, sum, sum, "");
    }
    return out;
  }

  const scales = locale === "en" ? EN : SCALES[locale];
  const group = locale === "en" ? "," : locale === "fr-FR" ? " " : "[. ]";
  const decimal = locale === "en" ? "." : ",";
  const scaled = `(?:[ -]${locale === "en" ? "+" : "*"}(${scales.map(([w]) => (w === "m" || w === "md" ? `${w}(?= ?[$€£])` : w)).join("|")})(?!\\p{L}))?`;
  const re = new RegExp(`${START}(?:(\\d{1,3}(?:${group}\\d{3})+(?:[${decimal}]\\d+)?)|(\\d+(?:[.,]\\d+)?))(?!\\d)${scaled}`, "gu");
  for (const m of text.matchAll(re)) {
    const factor = scales.find(([w]) => w === m[3])?.[1] ?? 1;
    const digits = m[1] ?? m[2];
    const good = m[1] !== undefined || !/[.,]/.test(digits) || digits.includes(decimal);
    const value = m[1] !== undefined
      ? Number(digits.replace(new RegExp(group, "g"), "").replace(decimal, "."))
      : Number(digits.replace(",", "."));
    // An English source has no second way to write a number, so an odd one is taken at its English value.
    add(m, good ? value * factor : locale === "en" ? english(digits) * factor : null, english(digits) * factor, m[3] ?? "");
    const letter = locale === "en" && /[$€£] ?$/.test(text.slice(0, m.index)) ? text.slice(m.index + m[0].length).match(/^([kmbt])(?!\p{L})/u)?.[1] : undefined;
    if (letter) out[out.length - 1].also = exact(value * { k: 1e3, m: 1e6, b: 1e9, t: 1e12 }[letter]!);
  }
  return out;
}

const plainNumber = (n: number, locale: Locale) => new Intl.NumberFormat(locale, { maximumFractionDigits: 6 }).format(n);

export function formatNumber(value: number, scale: string, locale: Locale): string {
  if (isEastAsian(locale)) {
    const unit = scale ? SCALES[locale].filter(([w]) => w.length === 1).find(([, v]) => value >= v) : undefined;
    return unit ? plainNumber(value / unit[1], locale) + unit[0] : plainNumber(value, locale);
  }
  const factor = EN.find(([w]) => w === scale)?.[1] ?? 1;
  const name = NAMED[locale]?.[factor];
  if (!name) return plainNumber(value, locale);
  const n = exact(value / factor);
  const singular = locale === "fr-FR" ? n < 2 : n === 1;
  return `${plainNumber(n, locale)} ${name[singular ? 0 : 1]}`;
}

const EN_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const WORDS: Record<Locale, string[]> = {
  "de-DE": ["ein\\p{L}{0,2}", "zwei\\p{L}?", "drei", "vier", "funf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwolf"],
  "es-ES": ["una?|uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce"],
  "fr-FR": ["une?", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze"],
  "it-IT": ["un[oa]?", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici"],
  "ja-JP": ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"],
  "ko-KR": ["한|일|하나", "두|이|둘", "세|삼|셋", "네|사|넷", "다섯|오", "여섯|육", "일곱|칠", "여덟|팔", "아홉|구", "열|십", "열한|십일", "열두|십이"],
};

export interface NumberFault { message: string; missing: boolean; at?: { text: string; start: number; end: number }; /** What belongs in the place of `at`. */ want?: string }

const NOT_A_NAME = /^(?:About|Above|After|Almost|An?|Around|At|Below|By|Each|Every|For|From|In|Its|Just|Nearly|Of|On|Only|Our|Over|Roughly|Some|The|These|Those|To|Under|Up|With|Within)$/;
const DOTTED = /(?<![\p{L}\d.,-])\d+(?:\.\d+)+(?!\d|[.,]\d)/gu;
const hide = (t: string, start: number, length: number) => t.slice(0, start) + "\u0001".repeat(length) + t.slice(start + length);

/** Version numbers in an English line: 2.5.1, "version 2.5", "TLS 1.3". They are copied, not turned into decimals. */
function versions(source: string): RegExpMatchArray[] {
  return [...source.matchAll(DOTTED)].filter((m) => {
    if (m[0].split(".").length > 2) return true;
    if (/^(?: ?%|[KMBT]\b|[ -](?:thousand|million|billion|trillion))/.test(source.slice(m.index + m[0].length))) return false;
    const before = source.slice(0, m.index).match(/([\p{L}\d]+)[ \u00a0]$/u)?.[1] ?? "";
    return /^(?:versions?|releases?|v)$/i.test(before) || (/^\p{Lu}/u.test(before) && !NOT_A_NAME.test(before));
  });
}

/** Compares the numbers of two lines by value, not by their characters. */
export function numberFaults(source: string, target: string, locale: Locale): NumberFault[] {
  const faults: NumberFault[] = [];
  source = withoutNames(source);
  target = withoutNames(target);
  for (const v of versions(source)) {
    const dotted = [...target.matchAll(DOTTED)];
    const copied = dotted.find((m) => m[0] === v[0]);
    // "Llama 3,1" is odd but the value is right, so it is left to the comparison by value below.
    if (!copied && readNumbers(target, locale).some((t) => t.value === Number(v[0]))) continue;
    const others = dotted.filter((m) => m[0].split(".").length === v[0].split(".").length && !source.includes(m[0]));
    const instead = !copied && others.length === 1 ? others[0] : undefined;
    source = hide(source, v.index!, v[0].length);
    const seen = copied ?? instead;
    if (seen) target = hide(target, seen.index!, seen[0].length);
    if (!copied) {
      faults.push({ missing: true, want: v[0], at: instead && { text: instead[0], start: instead.index!, end: instead.index! + instead[0].length },
        message: instead ? `“${instead[0]}” is not the version in the source. Write ${v[0]}.` : `The version ${v[0]} must be in the target, written with a point.` });
    }
  }
  const spare = readNumbers(target, locale);
  const lost: NumberFound[] = [];
  for (const s of readNumbers(source, "en")) {
    const hit = spare.findIndex((t) => t.value === s.value || (s.also !== undefined && t.value === s.also));
    if (hit >= 0) spare.splice(hit, 1);
    else lost.push(s);
  }
  const low = fold(source);
  const allowed = new Set([...EN_WORDS, "twice", "both", "half"].flatMap((w, i) => (new RegExp(`\\b${w}\\b`).test(low) ? [i < 12 ? i + 1 : 2] : [])));
  MONTHS.forEach((m, i) => new RegExp(`\\b${m}\\b`).test(low) && allowed.add(i + 1));
  const target_ = fold(target);
  for (const s of lost) {
    const word = Number.isInteger(s.value) && s.value! >= 1 && s.value! <= 12 ? WORDS[locale][s.value! - 1] : "";
    const edge = isEastAsian(locale) ? ["", ""] : ["(?<!\\p{L})", "(?!\\p{L})"];
    if (word && new RegExp(`${edge[0]}(?:${word})${edge[1]}`, "u").test(target_)) continue;
    const want = formatNumber(s.value!, s.scale, locale);
    const same = spare.findIndex((t) => t.english === s.value);
    const free = spare.filter((t) => t.value === null || !allowed.has(t.value));
    const at = same >= 0 ? spare[same] : free.length === 1 && lost.length === 1 ? free[0] : undefined;
    if (at) spare.splice(spare.indexOf(at), 1);
    const reads = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 6 });
    let message = `The number ${s.text} is not in the target. Expected ${want}.`;
    if (at && same >= 0) {
      message = `${at.text} is written the English way${at.value === null ? "" : ` and reads as ${reads(at.value)} in ${LANGUAGE[locale]}`}. Write ${want}.`;
    } else if (at?.value != null) {
      const [a, b] = [at.value, s.value!];
      const times = Math.max(a, b) / Math.min(a, b);
      const off = Number.isInteger(exact(times)) && times >= 10 ? `, ${reads(exact(times))} times too ${a > b ? "much" : "little"}` : "";
      message = `“${at.text}” means ${reads(a)}${off}. The source says ${s.text}: write ${want}.`;
    }
    faults.push({ message, missing: true, want, at });
  }
  for (const t of spare) {
    if (t.value !== null && allowed.has(t.value)) continue;
    faults.push({ message: `${t.text} is in the target but not in the source.`, missing: false, at: t });
  }
  return faults;
}
