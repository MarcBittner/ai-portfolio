import { type Frac, Refused, add, cmp, div, frac, isInt, mul } from "./fraction.ts";
import { MONEY, type Unit, combine, raise, sameDims, unitOf } from "./units.ts";

export type Rel = "=" | "≈" | "<" | ">" | "≤" | "≥" | "≠";
export type Op = "+" | "-" | "×" | "÷" | "of" | "^" | "and" | "less than";
export type Num = {
  t: "num"; v: Frac; text: string; form: "int" | "dec" | "frac" | "word"; places: number; den: bigint | null; unit: Unit | null;
};
export type Tok =
  | Num
  | { t: "op"; op: Op }
  | { t: "open" }
  | { t: "close"; unit: Unit | null }
  /** soft: a word such as "is" or "makes", which is not always an equals sign */
  | { t: "rel"; rel: Rel; soft: boolean }
  | { t: "rem" }
  | { t: "blank" }
  /** a lone "sixths": a denominator that is named but not counted */
  | { t: "den"; d: bigint; text: string }
  /** a quantity in words that the rules do not know: "twice", "half as many" */
  | { t: "odd"; text: string }
  | { t: "word"; text: string }
  | { t: "stop"; end: boolean };

const ONES: Record<string, number> = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12,
  thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19,
};
const TENS: Record<string, number> = { twenty: 20, thirty: 30, forty: 40, fourty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
const SCALE: Record<string, number> = { thousand: 1000, million: 1_000_000, billion: 1_000_000_000 };
const DENOM: Record<string, number> = {
  half: 2, third: 3, quarter: 4, fourth: 4, fifth: 5, sixth: 6, seventh: 7, eighth: 8, ninth: 9, tenth: 10, eleventh: 11, twelfth: 12,
  fifteenth: 15, sixteenth: 16, twentieth: 20, hundredth: 100, thousandth: 1000,
};
const PLURAL_DENOM: Record<string, number> = { halves: 2 };
for (const [k, v] of Object.entries(DENOM)) if (k !== "half") PLURAL_DENOM[`${k}s`] = v;
const PLURAL_NUM: Record<string, number> = { sixes: 6 };
for (const [k, v] of Object.entries(ONES)) if (v > 1 && v !== 6 && v !== 10) PLURAL_NUM[`${k}s`] = v;
const PLURAL_PLACE: Record<string, number> = { ones: 1, tens: 10, hundreds: 100, thousands: 1000 };
const VULGAR: Record<string, [number, number]> = { "½": [1, 2], "¼": [1, 4], "¾": [3, 4], "⅓": [1, 3], "⅔": [2, 3], "⅕": [1, 5], "⅛": [1, 8], "⅜": [3, 8], "⅝": [5, 8], "⅞": [7, 8] };
const ODD = new Set(["twice", "double", "doubled", "doubles", "doubling", "triple", "tripled", "treble", "thrice", "half", "halve", "halved", "couple", "pair", "pairs", "dozens", "quadruple", "average", "ratio", "square", "squared", "cubed", "factor", "multiple"]);
/** "one" is not a number in "this one" or "one of the horses". */
const ONE_AFTER = new Set(["this", "that", "each", "the", "which", "another", "every", "last", "next", "no", "any", "only", "other", "first", "by"]);
const ONE_BEFORE = new Set(["another", "by", "at", "day", "side", "way"]);

const MAX_LINE = 2000;
type Raw = Tok | { t: "w"; text: string };

function scan(s: string): Raw[] {
  if (s.length > MAX_LINE) throw new Refused(`the line is longer than ${MAX_LINE} characters`);
  const out: Raw[] = [];
  let i = 0;
  const num = (v: Frac, text: string, form: Num["form"], places = 0, den: bigint | null = null) => out.push({ t: "num", v, text, form, places, den, unit: null });
  const big = (d: string) => {
    if (d.length > 40) throw new Refused("a number has more than 40 digits");
    return BigInt(d);
  };
  while (i < s.length) {
    const rest = s.slice(i);
    const c = s[i]!;
    let m: RegExpMatchArray | null;
    if ((m = rest.match(/^\d{1,2}:\d{2}\b/)) || (m = rest.match(/^\d+(st|nd|rd|th)\b/i))) {
      out.push(m[0].includes(":") ? { t: "odd", text: m[0] } : { t: "w", text: m[0].toLowerCase() });
    } else if ((m = rest.match(/^\d+(?:\.\d+)?e[+-]?\d+\b/i))) {
      out.push({ t: "odd", text: m[0] });
    } else if ((m = rest.match(/^\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?![\d/.,]|\s*\d)/))) {
      num(frac(big(m[0].replace(/\D/g, ""))), m[0], "int");
    } else if ((m = rest.match(/^(\d+)[ \u00a0](\d+)\/(\d+)(?![\d/]|\.\d)/)) && BigInt(m[2]!.slice(0, 41)) < BigInt(m[3]!.slice(0, 41)) && m[3] !== "0") {
      const den = big(m[3]!);
      num(add(frac(big(m[1]!)), frac(big(m[2]!), den)), m[0], "frac", 0, den);
    } else if ((m = rest.match(/^(\d+) ?([½¼¾⅓⅔⅕⅛⅜⅝⅞])/)) || (m = rest.match(/^()([½¼¾⅓⅔⅕⅛⅜⅝⅞])/))) {
      const [a, b] = VULGAR[m[2]!]!;
      num(add(frac(big(m[1] || "0")), frac(a, b)), m[0], "frac", 0, BigInt(b));
    } else if ((m = rest.match(/^(\d+)\/(\d+)(?!\d|\.\d)/)) && !/^0+$/.test(m[2]!)) {
      num(frac(big(m[1]!), big(m[2]!)), m[0], "frac", 0, big(m[2]!));
    } else if ((m = rest.match(/^(\d{1,3}(?:,\d{3})+(?!\d)|\d+)?\.(\d+)/)) || (m = rest.match(/^(\d{1,3}(?:,\d{3})+(?!\d)|\d+)/))) {
      const whole = (m[1] ?? "0").replaceAll(",", "");
      const part = m[2] ?? "";
      num(frac(big(whole + part), 10n ** BigInt(part.length)), m[0], part ? "dec" : "int", part.length);
    } else if ((m = rest.match(/^(km\/h|m\/s)\b/i))) {
      out.push({ t: "w", text: m[0].toLowerCase() });
    } else if ((m = rest.match(/^°\s?C?(?![a-z])/i))) {
      out.push({ t: "w", text: "°" });
    } else if ((m = rest.match(/^\p{L}+(?:['’]\p{L}+)?[²³]?/u))) {
      const lower = m[0].toLowerCase();
      const prev = out.at(-1);
      if (lower === "x" && (prev?.t === "num" || prev?.t === "w") && /^x\s*[\d(]/i.test(rest)) out.push({ t: "op", op: "×" });
      else out.push({ t: "w", text: lower });
    } else if (MONEY.has(c) || c === "¢") {
      out.push({ t: "w", text: c });
    } else if (c === "%") {
      const p = out.at(-1);
      if (p?.t === "num" && !p.unit) { p.v = div(p.v, frac(100)); p.text += "%"; } else out.push({ t: "odd", text: "%" });
    } else if (c === "²" || c === "³") {
      out.push({ t: "op", op: "^" });
      num(frac(c === "²" ? 2 : 3), c, "int");
    } else if ("×·*⋅∙".includes(c)) out.push({ t: "op", op: "×" });
    else if ("÷/".includes(c)) out.push({ t: "op", op: "÷" });
    else if (c === "+") out.push({ t: "op", op: "+" });
    else if (c === "^") out.push({ t: "op", op: "^" });
    else if ("-−–".includes(c)) {
      const letterBefore = /\p{L}/u.test(s[i - 1] ?? "");
      const after = rest.slice(1).trimStart()[0] ?? "";
      if (letterBefore && /\p{L}/u.test(s[i + 1] ?? "")) { /* a hyphen inside a word */ }
      else if (/[\d.$€£(½¼¾]/.test(after) || /^\s+[-−–][\d.(½¼¾$€£]/.test(rest.slice(1))) out.push({ t: "op", op: "-" });
      else out.push({ t: "stop", end: false });
    } else if ("([{".includes(c)) out.push({ t: "open" });
    else if (")]}".includes(c)) out.push({ t: "close", unit: null });
    else if ((m = rest.match(/^(<=|>=|!=|[=≈<>≤≥≠])/))) {
      const map: Record<string, Rel> = { "<=": "≤", ">=": "≥", "!=": "≠" };
      out.push({ t: "rel", rel: map[m[0]] ?? (m[0] as Rel), soft: false });
    } else if ((m = rest.match(/^(_+|□|▢|\?(?=\s*[+\-−×÷=<>)]))/)) || (c === "?" && lastIsRel(out) && (m = ["?"] as unknown as RegExpMatchArray))) out.push({ t: "blank" });
    else if ("√π!∑".includes(c) && !(c === "!" && !/\d/.test(s[i - 1] ?? ""))) out.push({ t: "odd", text: c });
    else if (/[.,;:!?\n—|]/.test(c)) out.push({ t: "stop", end: /[.!?\n]/.test(c) });
    i += m ? m[0].length : c.length;
  }
  return out;
}

const lastIsRel = (out: Raw[]) => out.at(-1)?.t === "rel";

/** Reads a whole number in words at position i. Returns the value and the next position. */
function cardinal(w: (i: number) => string, i: number): [bigint, number] | null {
  const start = i;
  let total = 0n;
  let current = 0n;
  let last: "" | "one" | "ten" | "hundred" | "scale" = "";
  let smallest = Infinity;
  for (;;) {
    const x = w(i);
    if (x === "a" && last === "" && (w(i + 1) === "hundred" || w(i + 1) in SCALE)) { current = 1n; last = "one"; i++; continue; }
    if (x in ONES) {
      const v = ONES[x]!;
      if (last === "one" || (last === "ten" && (v > 9 || v === 0)) || (last !== "" && v === 0)) break;
      current += BigInt(v); last = "one"; i++; continue;
    }
    if (x in TENS) {
      if (last === "one" || last === "ten") break;
      current += BigInt(TENS[x]!); last = "ten"; i++; continue;
    }
    if (x === "hundred" && last !== "" && last !== "hundred" && last !== "scale" && current < 100n) { current *= 100n; last = "hundred"; i++; continue; }
    if (x in SCALE && last !== "" && last !== "scale" && SCALE[x]! < smallest) {
      total += current * BigInt(SCALE[x]!); smallest = SCALE[x]!; current = 0n; last = "scale"; i++; continue;
    }
    if (x === "and" && (last === "hundred" || last === "scale") && (w(i + 1) in ONES || w(i + 1) in TENS) && w(i + 2) !== "hundred") { i++; continue; }
    break;
  }
  return i > start ? [total + current, i] : null;
}

/** plain: keep "is", "times", "and" as words. The story rules read them as words. */
export function lex(s: string, plain = false): Tok[] {
  const raw = scan(s.replace(/\b(one|two|three)-(step|part|digit|dimensional|way)\b/gi, "many$2"));
  const out: Tok[] = [];
  const w = (i: number) => { const r = raw[i]; return r?.t === "w" ? r.text : ""; };
  const word = (v: Frac, text: string, den: bigint | null = null, places = 0): Num => ({ t: "num", v, text, form: "word", places, den, unit: null });
  const text = (a: number, b: number) => raw.slice(a, b).map((r) => (r.t === "w" ? r.text : r.t === "num" ? r.text : "")).join(" ");
  const isValue = (t: Tok | undefined) => t?.t === "num" || t?.t === "close";

  /** A number, in digits or words, with "and a half" and "three quarters" and scale words. */
  const number = (i: number): [Num, number] | null => {
    const r = raw[i];
    let base: Num | null = null;
    let j = i;
    if (r?.t === "num") { base = { ...r }; j = i + 1; }
    else if (w(i) === "point" && w(i + 1) in ONES) { base = word(frac(0), "0"); }
    else {
      const c = cardinal(w, i);
      if (c) { base = word(frac(c[0]), text(i, c[1])); j = c[1]; }
    }
    if (!base) {
      const a = w(i) === "a" || w(i) === "an";
      const k = a ? i + 1 : i;
      if (w(k) === "dozen") return [word(frac(12), text(i, k + 1)), k + 1];
      if (w(k) in DENOM && (a || (w(k) === "half" && (w(k + 1) === "of" || w(k + 1) === "a"))) && w(k + 1) !== "as") {
        const d = BigInt(DENOM[w(k)]!);
        return [word(frac(1, d), text(i, k + 1), d), k + 1 + (!a && w(k + 1) === "a" ? 1 : 0)];
      }
      return null;
    }
    const whole = isInt(base.v) && (base.form === "int" || base.form === "word");
    if (base.form === "word" || base.form === "int") {
      if (w(j) === "point" && w(j + 1) in ONES && ONES[w(j + 1)]! < 10) {
        let digits = "";
        let k = j + 1;
        while (w(k) in ONES && ONES[w(k)]! < 10) digits += ONES[w(k++)]!;
        return [word(add(base.v, frac(BigInt(digits), 10n ** BigInt(digits.length))), text(i, k), null, digits.length), k];
      }
      if (r?.t === "num" && w(j) in SCALE) { base = word(mul(base.v, frac(SCALE[w(j)]!)), text(i, j + 1)); j++; }
      else if (r?.t === "num" && w(j) === "hundred") { base = word(mul(base.v, frac(100)), text(i, j + 1)); j++; }
      if (w(j) === "dozen") return [word(mul(base.v, frac(12)), text(i, j + 1)), j + 1];
      if (w(j) in PLURAL_PLACE) return [word(mul(base.v, frac(PLURAL_PLACE[w(j)]!)), text(i, j + 1)), j + 1];
      const d = w(j) in PLURAL_DENOM ? PLURAL_DENOM[w(j)]! : base.v.n === 1n && w(j) in DENOM ? DENOM[w(j)]! : 0;
      if (whole && d && w(j + 1) !== "as") return [word(frac(base.v.n, d), text(i, j + 1), BigInt(d)), j + 1];
      if (whole && w(j) === "and") {
        const part = number(j + 1);
        if (part && part[0].form === "word" && part[0].den && part[0].v.n > 0n && part[0].v.n < part[0].v.d) return [word(add(base.v, part[0].v), text(i, part[1]), part[0].den), part[1]];
      }
    }
    if (w(j) === "percent" || (w(j) === "per" && w(j + 1) === "cent")) {
      const k = j + (w(j) === "percent" ? 1 : 2);
      return [{ ...base, v: div(base.v, frac(100)), text: text(i, k) }, k];
    }
    return [base, j];
  };

  /** A unit at position i: "m²", "square metres", "km per hour". */
  const unit = (i: number): [Unit, number] | null => {
    let u: Unit | null = null;
    let j = i;
    if ((w(i) === "square" || w(i) === "sq") && unitOf(w(i + 1))) { u = raise(unitOf(w(i + 1))!, 2); j = i + 2; }
    else if (w(i) === "cubic" && unitOf(w(i + 1))) { u = raise(unitOf(w(i + 1))!, 3); j = i + 2; }
    else if (w(i) === "km/h") return [combine(unitOf("km"), unitOf("hour"), -1).unit!, i + 1];
    else if (w(i) === "m/s") return [combine(unitOf("m"), unitOf("second"), -1).unit!, i + 1];
    else { u = MONEY.has(w(i)) ? null : unitOf(w(i)); j = i + 1; }
    if (!u) return null;
    if (u.label.startsWith("degree") && w(j) === "celsius") j++;
    if (w(j) === "per" && unitOf(w(j + 1))) return [combine(u, unitOf(w(j + 1)), -1).unit!, j + 2];
    return [u, j];
  };

  /** "divide 48 by 6", "add 4 and 6", "take 8 from 20": the verb says what the later word means. */
  let verb = "";
  for (let i = 0; i < raw.length; ) {
    const r = raw[i]!;
    const prev = out.at(-1);
    if (MONEY.has(w(i))) {
      const n = number(i + 1);
      if (n) { n[0].unit = unitOf(w(i)); n[0].text = w(i) + n[0].text; out.push(n[0]); i = n[1]; continue; }
    }
    const pointing = w(i) === "two" && ["these", "those", "the", "both", "all"].includes(w(i - 1));
    const pronoun = pointing || w(i) === "one" && (ONE_AFTER.has(w(i - 1)) || ONE_BEFORE.has(w(i + 1)) || (w(i + 1) === "of" && !(raw[i + 2]?.t === "num")) || w(i + 1) === "more" && w(i + 2) === "time");
    const n = pronoun ? null : number(i);
    if (n) {
      let [tok, j] = n;
      const u = unit(j);
      if (u && !(w(j) === "second" && w(j + 1) !== "" && tok.form === "word" && !plain)) { tok.unit = u[0]; tok.text += ` ${u[0].label}`; j = u[1]; }
      const before = prev?.t === "word" && prev.text === "and" ? out.at(-2) : prev;
      if (tok.unit && before?.t === "num" && before.unit && sameDims(tok.unit, before.unit) && cmp(before.unit.factor, tok.unit.factor) > 0 && !MONEY.has(before.unit.label)) {
        // "2 hours 15 minutes" is one amount
        if (before !== prev) out.pop();
        before.v = add(before.v, div(mul(tok.v, tok.unit.factor), before.unit.factor));
        before.text += ` ${tok.text}`;
        before.form = "frac";
        i = j;
        continue;
      }
      if (w(j) === "below" && w(j + 1) === "zero") { out.push({ t: "op", op: "-" }); j += 2; }
      out.push(tok);
      i = j;
      if (!plain && w(i) in PLURAL_NUM) { out.push({ t: "op", op: "×" }, word(frac(PLURAL_NUM[w(i)]!), w(i))); i++; }
      continue;
    }
    if (r.t !== "w") {
      if (r.t === "close") {
        const u = unit(i + 1);
        out.push({ t: "close", unit: u ? u[0] : null });
        i = u ? u[1] : i + 1;
      } else { if (r.t === "stop") verb = ""; out.push(r); i++; }
      continue;
    }
    const x = r.text;
    const nextIsNumber = (k: number): boolean => {
      const t = raw[k];
      return t?.t === "num" || t?.t === "open" || MONEY.has(w(k)) || (t?.t === "op" && t.op === "-") || ((w(k) === "minus" || w(k) === "negative") && nextIsNumber(k + 1)) || (w(k) !== "" && number(k) !== null);
    };
    const op = (o: Op, len: number) => { out.push({ t: "op", op: o }); i += len; };
    const rel = (q: Rel, len: number, soft: boolean) => { out.push({ t: "rel", rel: q, soft }); i += len; };
    if ((x === "minus" || x === "negative") && nextIsNumber(i + 1)) { op("-", 1); continue; }
    if (!plain) {
      const nounBefore = prev?.t === "word" && [out.at(-2), out.at(-3), out.at(-4)].some((t, k, a) => isValue(t) && a.slice(0, k).every((y) => y?.t === "word"));
      if (["add", "adding", "multiply", "multiplying", "divide", "dividing", "share", "split", "subtract", "subtracting", "take", "taking"].includes(x) && !isValue(prev) && !nounBefore) {
        verb = x.replace(/ing$/, "");
        out.push({ t: "word", text: x });
        i++;
        continue;
      }
      if (verb && (isValue(prev) || nounBefore)) {
        if (x === "and" && (verb === "add" || verb === "multiply") && nextIsNumber(i + 1)) { dropNouns(out); op(verb === "add" ? "+" : "×", 1); verb = ""; continue; }
        if ((x === "by" || x === "between" || x === "into") && (verb.startsWith("divid") || verb === "share" || verb === "split") && nextIsNumber(i + 1)) {
          if (verb === "split" && x === "into" && raw.slice(i).some((t) => t.t === "w" && t.text === "and")) { out.push({ t: "word", text: x }); i++; verb = ""; continue; }
          dropNouns(out); op("÷", 1); verb = ""; continue;
        }
        if (x === "from" && (verb === "subtract" || verb === "take" || verb === "tak") && nextIsNumber(i + 1)) { dropNouns(out); op("less than", 1); verb = ""; continue; }
      }
      const get = /^(?:(?:and|to|which|that|so|we|you) ){0,3}(?:get|gives|makes|is|gives us|gives you|gets)(?= |$)/.exec([x, w(i + 1), w(i + 2), w(i + 3), w(i + 4)].join(" "));
      if (get && get[0].includes(" ") && (isValue(prev) || nounBefore) && nextIsNumber(i + get[0].split(" ").length)) { dropNouns(out); rel("=", get[0].split(" ").length, true); continue; }
      if (x === "times" && isValue(prev)) { op("×", 1); continue; }
      if (x === "multiplied" && w(i + 1) === "by") { op("×", 2); continue; }
      if (x === "divided" && w(i + 1) === "by") { op("÷", 2); continue; }
      const shared = /^(shared|split|divided)( equally| evenly)?( between| among| by| into)/.exec([x, w(i + 1), w(i + 2)].join(" "));
      if (shared && (isValue(prev) || nounBefore)) {
        const len = shared[0].split(" ").length;
        if (nextIsNumber(i + len)) { dropNouns(out); op("÷", len); continue; }
      }
      if (x === "by" && isValue(prev) && nextIsNumber(i + 1)) { op("×", 1); continue; }
      if (x === "of" && w(i + 1) !== "" && ["a", "the", "these"].includes(w(i + 1)) && nextIsNumber(i + 2) && prev?.t === "num" && (prev.den || prev.text.includes("%"))) { op("of", 2); continue; }
      if (x === "of" && nextIsNumber(i + 1)) {
        if (prev?.t === "num" && (prev.den || prev.text.includes("%") || prev.text.includes("percent") || prev.text.includes("per cent"))) { op("of", 1); continue; }
        if (prev?.t === "word" && isValue(out.at(-2)) && prev.text !== "out") { out.pop(); op("×", 1); continue; }
      }
      if (x === "plus" || (x === "add" && isValue(prev)) || (x === "added" && w(i + 1) === "to")) { op("+", x === "added" ? 2 : 1); continue; }
      if (x === "minus" || (x === "subtract" && isValue(prev))) { op("-", 1); continue; }
      if (x === "take" && (isValue(prev) || nounBefore)) { dropNouns(out); op("-", w(i + 1) === "away" ? 2 : 1); continue; }
      const cmpWord = ["more", "greater", "bigger", "larger"].includes(x) ? ">" : ["less", "fewer", "smaller"].includes(x) ? "<" : null;
      if (cmpWord && w(i + 1) === "than" && nextIsNumber(i + 2)) {
        if (prev?.t === "num") { op(cmpWord === ">" ? "+" : "less than", 2); continue; }
        let k = out.length - 1;
        const at = (q: number) => { const t = out[q]; return t?.t === "word" ? t.text : ""; };
        while (["a", "bit", "much", "little", "slightly", "just"].includes(at(k))) k--;
        if (at(k) === "is" || at(k) === "are") { out.length = k; rel(cmpWord, 2, false); continue; }
      }
      if (x === "and" && isValue(prev) && nextIsNumber(i + 1)) { op("and", 1); continue; }
      if (x === "remainder" || (x === "r" && isValue(prev) && nextIsNumber(i + 1))) { if (isValue(prev) && nextIsNumber(i + 1)) { out.push({ t: "rem" }); i++; continue; } }
      const beforeComma = prev?.t === "stop" && !prev.end && isValue(out.at(-2));
      if ((x === "with" || (x === "and" && /^(left|remaining)$/.test(w((number(i + 1) ?? [0, -1])[1])))) && (isValue(prev) || beforeComma)) {
        if (beforeComma && number(i + 1)) out.pop();
        const k = number(i + 1);
        if (k && (w(k[1]) === "left" || w(k[1]) === "remaining")) { out.push({ t: "rem" }, k[0]); i = k[1] + (w(k[1] + 1) === "over" ? 2 : 1); continue; }
        if (w(i + 1) === "remainder" || (w(i + 1) === "a" && w(i + 2) === "remainder" && w(i + 3) === "of")) { out.push({ t: "rem" }); i += w(i + 1) === "remainder" ? 2 : 4; continue; }
      }
      const hard = /^(equals|(?:is |are )?equal to|(?:is |are )?equal|(?:is |are )?the same as)(?= |$)/.exec([x, w(i + 1), w(i + 2), w(i + 3)].join(" "));
      if (hard && (isValue(prev) || nounBefore) && nextIsNumber(i + hard[0].split(" ").length)) { dropNouns(out); rel("=", hard[0].split(" ").length, false); continue; }
      if (["is", "are", "makes", "make", "gives", "give", "leaves", "leave", "becomes", "totals"].includes(x) && (isValue(prev) || nounBefore)) {
        if (w(i + 1) === "not" && nextIsNumber(i + 2)) { dropNouns(out); rel("≠", 2, true); continue; }
        if (["about", "roughly", "nearly", "almost", "around"].includes(w(i + 1)) && nextIsNumber(i + 2)) { dropNouns(out); rel("≈", 2, true); continue; }
        if (nextIsNumber(i + 1)) { dropNouns(out); rel("=", 1, true); continue; }
      }
    }
    if (x in PLURAL_DENOM) { out.push({ t: "den", d: BigInt(PLURAL_DENOM[x]!), text: x }); i++; continue; }
    if (x in PLURAL_NUM) { out.push(word(frac(PLURAL_NUM[x]!), x)); i++; continue; }
    if (ODD.has(x)) {
      const tail = w(i + 1) === "as" ? 3 : 1;
      out.push({ t: "odd", text: text(i, i + tail) });
      i += tail;
      continue;
    }
    out.push({ t: "word", text: x });
    i++;
  }
  return out;
}

function dropNouns(out: Tok[]) {
  while (out.at(-1)?.t === "word") out.pop();
}
