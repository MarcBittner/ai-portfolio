/** Finds dates, amounts and other facts in an English letter and in its translation, and compares them line by line. */
export type Kind = "date" | "time" | "money" | "phone" | "percent" | "web" | "case" | "number";
export interface Fact { kind: Kind; /** More than one when a reader could take it in two ways. */ values: string[]; raw: string; line: number; at: number; unreal?: boolean }
export type Status = "ok" | "look" | "bad";
export interface Row { kind: Kind | "words" | "term" | "language" | "lines"; english: string; found: string; status: Status; note: string }
export interface Result { rows: Row[]; verdict: "match" | "look" | "block" }

export const LANGUAGES = ["Spanish", "Vietnamese", "Chinese", "Haitian Creole"];
const MONTHS: Record<string, string> = {
  English: "january february march april may june july august september october november december",
  Spanish: "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
  "Haitian Creole": "janvye fevriye mas avril me jen jiyè out septanm oktòb novanm desanm",
};
const SHORT = "jan feb mar apr may jun jul aug sep oct nov dec";
const NAMES = "January February March April May June July August September October November December".split(" ");

function monthTable(language: string | null): Map<string, number> {
  const t = new Map<string, number>();
  for (const words of [SHORT, MONTHS.English, language ? MONTHS[language] : ""]) (words || "").split(" ").forEach((w, i) => w && t.set(w, i + 1));
  t.set("sept", 9);
  if (language === "Spanish") t.set("setiembre", 9);
  return t;
}

function day(y: string | undefined, m: number, d: number): string | null {
  const year = !y ? 2028 : +y < 100 ? 2000 + +y : +y;
  if (m < 1 || m > 12 || d < 1 || d > new Date(Date.UTC(year, m, 0)).getUTCDate()) return null;
  return `${y ? year : "????"}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

export function cents(s: string): string | null {
  const last = Math.max(s.lastIndexOf("."), s.lastIndexOf(","));
  const decimals = last >= 0 && s.length - last - 1 !== 3 ? s.slice(last + 1) : "";
  if (decimals.length > 2) return null;
  const whole = (decimals ? s.slice(0, last) : s).replace(/[.,]/g, "");
  return String(BigInt(whole || "0") * 100n + BigInt(decimals.padEnd(2, "0") || "0"));
}

type Found = { values: string[]; unreal?: boolean } | null;
const one = (v: string | null): Found => (v ? { values: [v] } : null);

const AFTER = String.raw`(?:\s?(a\.\s?m\.|p\.\s?m\.|[ap]m(?![a-z])|de la (?:mañana|madrugada|tarde|noche)|del mediodía|sáng|trưa|chiều|tối|đêm|nan maten|nan apremidi|nan aswè|dimaten|diswa))`;
const BEFORE = "(上午|早上|中午|下午|晚上)";

function minutes(h: number, m: number, word: string | undefined): Found {
  if (m > 59 || h > 24) return null;
  if (!word) return h >= 1 && h <= 12 ? { values: [String((h % 12) * 60 + m), String((h % 12) * 60 + m + 720)] } : one(String((h % 24) * 60 + m));
  if (h > 12) return one(String((h % 24) * 60 + m));
  const w = word.toLowerCase().replace(/\s/g, "");
  if (/trưa|中午|mediodía/.test(w)) return one(String(((h === 12 || h === 11) ? h : h + 12) * 60 + m));
  const night = h === 12 && /noche|đêm|tối|晚上|aswè|diswa/.test(w);
  const am = night || /^a\.?m|mañana|madrugada|sáng|maten|上午|早上/.test(w);
  return one(String((h % 12) * 60 + m + (am ? 0 : 720)));
}

const cache = new Map<string | null, [Kind, RegExp, (m: RegExpExecArray) => Found][]>();
/** The order matters: what a rule takes, the next ones no longer see. */
function rulesFor(language: string | null) {
  const known = cache.get(language);
  if (known) return known;
  const table = monthTable(language);
  const month = `(${[...table.keys()].sort((a, b) => b.length - a.length).join("|")})`;
  const end = "(?![a-zà-ỹ])";
  const named = (y: string | undefined, mo: string, d: string): Found => one(day(y, table.get(mo.toLowerCase())!, +d));
  const numeric = (y: string | undefined, a: string, b: string): Found => {
    const monthFirst = day(y, +a, +b);
    if (!language) return monthFirst ? one(monthFirst) : { values: [`${a}/${b}${y ? `/${y}` : ""}`], unreal: true };
    const all = [...new Set([monthFirst, day(y, +b, +a)].filter((x): x is string => !!x))];
    return all.length ? { values: all } : { values: [`${a}/${b}${y ? `/${y}` : ""}`], unreal: true };
  };
  const rules: [Kind, RegExp, (m: RegExpExecArray) => Found][] = [
    ["web", /(?:https?:\/\/|www\.)[^\s<>"，。]+[^\s<>"，。.,;:)]|[\w.+-]{1,64}@[\w-]{1,64}(?:\.[\w-]{1,64})+|\b(?:[a-z0-9-]{1,40}\.){1,4}(?:gov|org|com|net|us)\b(?:\/[^\s<>"，。]*[^\s<>"，。.,;:)])?/gi, (m) => one(m[0].toLowerCase())],
    ["phone", /(?<![\d])(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\s?\d{3}[-. ]\d{4}(?!\d)/g, (m) => one(m[0].replace(/\D/g, "").slice(-10))],
    ["case", /(?<![A-Za-z0-9])[A-Z]{1,5}-?\d{4,12}(?![A-Za-z0-9])/g, (m) => one(m[0].replace("-", ""))],
    ["date", /(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)/g, (m) => one(day(m[1], +m[2], +m[3]))],
    ["date", /(?<!\d)(?:(\d{4})\s?年\s?)?(\d{1,2})\s?月\s?(\d{1,2})\s?[日号號]/g, (m) => one(day(m[1], +m[2], +m[3]))],
    ["date", /(?<!\d)(?:ngày\s)?(\d{1,2})\s?tháng\s?(\d{1,2})(?!\d)(?:,?\s?năm\s?(\d{4}))?/gi, (m) => one(day(m[3], +m[2], +m[1]))],
    ["date", new RegExp(String.raw`(?<![\d/])(\d{1,2})(?:st|nd|rd|th|o|ro|er|ye)?\s(?:de\s|of\s)?${month}${end}\.?(?:,?\s(?:de\s|del\s)?(\d{4})(?!\d))?`, "gi"), (m) => named(m[3], m[2], m[1])],
    ["date", new RegExp(String.raw`(?<![a-zà-ỹ])${month}\.?\s(\d{1,2})(?!\d)(?:st|nd|rd|th)?(?:,?\s(\d{4})(?!\d))?`, "gi"), (m) => named(m[3], m[1], m[2])],
    ["date", /(?<![\d/.-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/])/g, (m) => numeric(m[4], m[1], m[3])],
    ["money", /(?:US)?\$\s?(\d[\d.,]{0,15}\d|\d)/g, (m) => one(cents(m[1]))],
    ["money", /(?<![\d.,])(\d[\d.,]{0,15}\d|\d)\s?(?:USD|dollars?|dólares|dólar|dola|đô la|đô|美元|美金|元)/gi, (m) => one(cents(m[1]))],
    ["percent", /(?<![\d.,])(\d{1,3}(?:[.,]\d{1,3})?)\s?(?:%|percent|por ciento|phần trăm|pousan)/gi, (m) => one(m[1].replace(",", "."))],
    ["time", new RegExp(String.raw`(?<![\d:])(\d{1,2}):(\d{2})(?!\d)${AFTER}`, "gi"), (m) => minutes(+m[1], +m[2], m[3])],
    ["time", new RegExp(String.raw`(?<![\d:])(\d{1,2})\s?giờ(?:\s?(\d{2}|rưỡi)(?!\d))?${AFTER}?`, "gi"), (m) => minutes(+m[1], m[2] === "rưỡi" ? 30 : +(m[2] ?? 0), m[3])],
    ["time", new RegExp(String.raw`${BEFORE}?\s?(?<!\d)(\d{1,2})(?::(\d{2})(?!\d)|[点點时時](?:(半)|(\d{1,2})分?)?)`, "g"), (m) => minutes(+m[2], m[4] ? 30 : +(m[3] ?? m[5] ?? 0), m[1])],
    ["time", new RegExp(String.raw`(?<![\d:.,])(\d{1,2})${AFTER}`, "gi"), (m) => (+m[1] >= 1 && +m[1] <= 12 ? minutes(+m[1], 0, m[2]) : null)],
    ["number", /\d+(?:[.,]\d+)*/g, (m) => one(m[0].replace(/[.,]/g, ""))],
  ];
  cache.set(language, rules);
  return rules;
}

export const linesOf = (text: string): string[] =>
  text.normalize("NFKC").split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean);

/** language null reads an English letter, where 03/04 is always March 4. */
export function findFacts(text: string, language: string | null): Fact[] {
  const out: Fact[] = [];
  linesOf(text).forEach((source, line) => {
    let rest = source;
    for (const [kind, pattern, read] of rulesFor(language)) {
      const seen = rest;
      for (const m of seen.matchAll(pattern)) {
        const f = read(m as RegExpExecArray);
        if (!f) continue;
        const lead = m[0].length - m[0].trimStart().length;
        out.push({ kind, ...f, raw: m[0].trim(), line, at: m.index + lead });
        rest = rest.slice(0, m.index) + "\u0001".repeat(m[0].length) + rest.slice(m.index + m[0].length);
      }
    }
  });
  return out.sort((a, b) => a.line - b.line || a.at - b.at);
}

export function say(kind: Kind, value: string): string {
  if (kind === "date") {
    const [y, m, d] = value.split("-");
    return m && d ? `${NAMES[+m - 1]} ${+d}${y === "????" ? "" : `, ${y}`}` : value;
  }
  if (kind === "time") return `${Math.floor(+value / 60) % 12 || 12}:${String(+value % 60).padStart(2, "0")} ${+value < 720 ? "AM" : "PM"}`;
  if (kind === "money") return `$${(Number(value) / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`;
  if (kind === "percent") return `${value}%`;
  return kind === "phone" ? value.replace(/^(\d{3})(\d{3})(\d{4})$/, "($1) $2-$3") : value;
}

export const TERMS: { english: RegExp; name: string; forms: Record<string, string[]> }[] = [
  { name: "fair hearing", english: /fair hearing/i, forms: { Spanish: ["audiencia imparcial"], Vietnamese: ["điều trần công bằng"], Chinese: ["公平听证", "公平聽證"] } },
  { name: "food benefits", english: /food benefits/i, forms: { Spanish: ["beneficios de alimentos"], Vietnamese: ["trợ cấp thực phẩm"], Chinese: ["食品福利", "食品補助"] } },
];

const COUNT = "two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand";
/** Numbers, days and hours in words. "one" counts only before a length of time, because it is mostly a pronoun. */
const IN_WORDS = new RegExp(String.raw`\b(?:(?:${COUNT})(?:[ -](?:one|${COUNT}))*|one (?:hour|day|week|month|year)|(?:mon|tues|wednes|thurs|fri|satur|sun)day|noon|midnight|today|tomorrow)\b`, "gi");

const words = (s: string) => s.toLowerCase().replace(/[^a-z\s]/g, " ").split(/\s+/).filter(Boolean);
export const sentencesOf = (line: string): string[] => line.split(/(?<=[.!?。！？])\s+/).filter(Boolean);
const sameButYear = (a: string, b: string) => a !== b && (a.startsWith("????") || b.startsWith("????")) && a.slice(4) === b.slice(4);

export function checkLetter(english: string, translation: string, language: string): Result {
  const rows: Row[] = [];
  const add = (kind: Row["kind"], englishText: string, found: string, status: Status, note: string) => rows.push({ kind, english: englishText, found, status, note });
  const source = findFacts(english, null);
  const target = findFacts(translation, language);
  const from = linesOf(english);
  const to = linesOf(translation);
  const aligned = from.length === to.length;
  const free = new Set(target);
  const partner = new Map<Fact, Fact>();
  const fits = (s: Fact, t: Fact) => !s.unreal && s.kind === t.kind && t.values.some((v) => v === s.values[0] || (s.kind === "date" && sameButYear(v, s.values[0])));
  const pair = (test: (s: Fact, t: Fact) => boolean) => {
    for (const s of source) {
      if (partner.has(s)) continue;
      const t = [...free].find((x) => test(s, x));
      if (t) { partner.set(s, t); free.delete(t); }
    }
  };
  const near = (s: Fact, t: Fact) => !aligned || s.line === t.line;
  pair((s, t) => near(s, t) && fits(s, t) && t.values.length === 1 && t.values[0] === s.values[0]);
  pair((s, t) => near(s, t) && fits(s, t));
  // What is left in the same line and of the same kind is most likely this fact, written wrong.
  pair((s, t) => near(s, t) && s.kind === t.kind);

  for (const s of source) {
    const t = partner.get(s);
    const v = s.values[0];
    if (s.unreal) add(s.kind, s.raw, t?.raw ?? "", "bad", "The English letter itself has a date that does not exist. Correct that first.");
    else if (!t) {
      const elsewhere = target.find((x) => fits(s, x));
      if (elsewhere) add(s.kind, s.raw, elsewhere.raw, "bad", "It stands in another line of the translation, next to a different sentence.");
      else add(s.kind, s.raw, "", s.kind === "number" ? "look" : "bad", s.kind === "number" ? "Not found as digits. It may be written as a word." : "Not found in the translation.");
    } else if (!fits(s, t)) add(s.kind, s.raw, t.raw, "bad", t.unreal ? "This date does not exist." : `The letter says ${say(s.kind, v)}, the translation says ${t.values.map((x) => say(s.kind, x)).join(" or ")}.`);
    else if (t.values.length > 1) {
      const other = t.values.find((x) => x !== v && !sameButYear(x, v));
      add(s.kind, s.raw, t.raw, "look", s.kind === "time" ? "Morning or afternoon is missing." : `A reader may take this as ${say(s.kind, other ?? t.values[1])}. Write the month as a word.`);
    } else if (t.values[0] !== v) add(s.kind, s.raw, t.raw, "look", "Only one of the two names the year.");
    else {
      const same = source.filter((x) => x !== s && x.line === s.line && x.kind === s.kind && x.values[0] !== v && partner.get(x)?.line === t.line);
      const turned = same.some((x) => x.at < s.at !== partner.get(x)!.at < t.at);
      add(s.kind, s.raw, t.raw, turned ? "look" : "ok", turned ? "Two of these changed places. Check which is which." : "");
    }
  }
  for (const t of free) if (!source.some((s) => !partner.has(s) && fits(s, t))) add(t.kind, "", t.raw, t.kind === "number" ? "look" : "bad", "This is not in the English letter.");

  for (const w of new Set(from.flatMap((l) => l.match(IN_WORDS) ?? []))) add("words", w, "", "look", "The check reads digits, not words. Compare this one yourself.");

  for (const term of TERMS) {
    const forms = term.forms[language];
    if (!forms || !term.english.test(english)) continue;
    const hit = forms.find((f) => translation.normalize("NFKC").toLowerCase().includes(f.normalize("NFKC")));
    add("term", term.name, hit ?? "", hit ? "ok" : "bad", hit ? "" : `The required term is “${forms[0]}”.`);
  }

  if (!LANGUAGES.includes(language)) add("language", language, "", "look", "Month names and required terms of this language are not known here. Facts written in digits are still compared.");
  const has = (re: RegExp) => re.test(translation);
  if ((language === "Chinese" && !has(/\p{Script=Han}/u)) || (language === "Vietnamese" && !has(/[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i))) {
    add("language", language, "", "bad", `This text does not look like ${language}.`);
  }
  if (!aligned) add("lines", String(from.length), String(to.length), "look", "The number of lines differs. A sentence may be missing, and facts cannot be compared line by line.");
  const flat = ` ${words(translation).join(" ")} `;
  for (const s of new Set(from.flatMap(sentencesOf))) {
    const w = words(s);
    if (w.length >= 4 && flat.includes(` ${w.join(" ")} `)) add("language", s.length > 80 ? `${s.slice(0, 80)}…` : s, "", "bad", "This sentence is still in English.");
  }
  return { rows, verdict: rows.some((r) => r.status === "bad") ? "block" : rows.some((r) => r.status === "look") ? "look" : "match" };
}

/** Takes every fact out, so a model can neither see nor change it. */
export function maskLetter(english: string): { text: string; facts: Fact[] } {
  const facts = findFacts(english, null);
  const lines = linesOf(english);
  for (let i = facts.length - 1; i >= 0; i--) {
    const f = facts[i];
    lines[f.line] = `${lines[f.line].slice(0, f.at)}{f${i + 1}}${lines[f.line].slice(f.at + f.raw.length)}`;
  }
  return { text: lines.join("\n"), facts };
}

export function write(f: Fact, language: string): string {
  const v = f.values[0];
  if (f.kind === "date" && !f.unreal) {
    const [y, m, d] = v.split("-");
    const year = y === "????" ? "" : y;
    const name = MONTHS[language]?.split(" ")[+m - 1];
    if (language === "Spanish") return `${+d} de ${name}${year && ` de ${year}`}`;
    if (language === "Vietnamese") return `ngày ${+d} tháng ${+m}${year && ` năm ${year}`}`;
    if (language === "Chinese") return `${year && `${year}年`}${+m}月${+d}日`;
    if (language === "Haitian Creole") return `${+d} ${name}${year && ` ${year}`}`;
  }
  if (f.kind === "time" && f.values.length === 1) {
    const t = +v;
    const h = Math.floor(t / 60);
    const clock = `${h % 12 || 12}:${String(t % 60).padStart(2, "0")}`;
    if (language === "Spanish") return `${clock} ${h < 12 ? "a. m." : "p. m."}`;
    if (language === "Vietnamese") return `${clock} ${h < 1 ? "đêm" : h < 11 ? "sáng" : h < 13 ? "trưa" : h < 18 ? "chiều" : "tối"}`;
    if (language === "Chinese") return `${h < 12 ? "上午" : "下午"}${clock}`;
  }
  return f.raw;
}

export const fill = (text: string, facts: Fact[], language: string): string =>
  text.replace(/\{f(\d+)\}(\.?)/g, (whole, n, dot) => {
    if (!facts[+n - 1]) return whole;
    const value = write(facts[+n - 1], language);
    return value.endsWith(".") ? value : value + dot;
  });
