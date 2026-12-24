import { type Reading, type Run, type Side, type Val, ZeroDivision, checkRun, read, same, showVal } from "./expr.ts";
import { type Frac, Refused, eq, frac, isInt } from "./fraction.ts";
import { type Tok, lex } from "./lex.ts";
import { breaksLimit, limitsFor } from "./limits.ts";
import { hasUnknownRelation, readStory } from "./story.ts";
import { sameDims } from "./units.ts";
import type { Limits, LineCheck, Practice } from "./types.ts";

export type Rules = { grade: number; limits: Limits | null };
export const rulesFor = (grade: number, own?: Partial<Limits>): Rules => ({ grade, limits: limitsFor(grade, own) });
const asRules = (r: Rules | number) => (typeof r === "number" ? rulesFor(r) : r);

const PERSON = "A person must read this line.";
const right: LineCheck = { verdict: "right" };
const unsure = (why: string): LineCheck => ({ verdict: "not_checked", kind: "unreadable", reason: `${why} ${PERSON}` });
const wrong = (kind: LineCheck["kind"], reason: string): LineCheck => ({ verdict: "wrong", kind, reason });

/** Anything that cannot be worked out safely is "not checked". It is never a pass and never an error for the caller. */
function guard(f: () => LineCheck): LineCheck {
  try {
    return f();
  } catch (e) {
    if (e instanceof Refused) return unsure(`Refused: ${e.message}.`);
    if (e instanceof ZeroDivision) return wrong("equation", "This line divides by zero.");
    throw e;
  }
}

/** Child-friendly numbers a line may name without a sum: 300 and 40 for 345, 3 and 4 for 3/4. */
function partsOf(v: Frac): Frac[] {
  const out: Frac[] = [];
  const n = v.n < 0n ? -v.n : v.n;
  if (isInt(v)) {
    const s = n.toString();
    for (let i = 0; i < s.length; i++) {
      out.push(frac(BigInt(s[i]!) * 10n ** BigInt(s.length - 1 - i)), frac(BigInt(s.slice(i))), frac(BigInt(s.slice(0, i + 1)) * 10n ** BigInt(s.length - 1 - i)));
    }
  } else {
    out.push(frac(n), frac(v.d), frac(n / v.d), frac(n % v.d, v.d), frac(n % v.d));
    for (let place = 1n; place <= 6n; place++) {
      const p = 10n ** place;
      if (p % v.d === 0n) {
        const s = ((n * p) / v.d).toString();
        for (let i = 0; i < s.length; i++) out.push(frac(BigInt(s[i]!) * 10n ** BigInt(s.length - 1 - i), p), frac(BigInt(s.slice(0, i + 1)) * 10n ** BigInt(s.length - 1 - i), p));
        break;
      }
    }
  }
  return out.filter((x) => x.n !== 0n);
}

type Named = { v: Frac; unit: Val["unit"] };
class Known {
  private list: Named[] = [];
  private written: Named[] = [];
  private pieces: Frac[] = [];
  add(v: Val | Named) {
    this.list.push({ v: v.v, unit: v.unit });
    if ("rem" in v && v.rem) this.list.push({ v: v.rem.q, unit: null }, { v: v.rem.r, unit: null });
    return this;
  }
  addReading(r: Reading) {
    for (const n of r.numbers) {
      this.add(n);
      this.written.push(n);
      const raw = /^(\d+)\/(\d+)$/.exec(n.text.split(" ")[0]!);
      // 4/8 is stored as 1/2, but a step may still talk about its 4 and its 8
      if (raw) this.pieces.push(frac(BigInt(raw[1]!)), frac(BigInt(raw[2]!)));
    }
    for (const run of r.runs) for (const s of run.sides) this.addSide(s);
    return this;
  }
  addSide(s: Side) {
    for (const l of s.trace.literals) { this.add({ v: l.v, unit: l.num.unit }); this.written.push({ v: l.v, unit: l.num.unit }); }
    for (const x of s.trace.values) {
      this.add(x);
      const d = x.division;
      if (d && isInt(d.a) && isInt(d.b) && d.b.n > 0n && d.a.n >= 0n) {
        const whole = d.a.n / d.b.n;
        this.add({ v: frac(whole), unit: null }).add({ v: frac(d.a.n % d.b.n), unit: null }).add({ v: frac(whole * d.b.n), unit: null });
      }
    }
    return this.add(s.val);
  }
  has(x: Named, withParts = false): boolean {
    return this.list.some((k) => same(k, x).ok) || (withParts && !x.unit && this.pieces.some((p) => eq(p, x.v))) || (withParts && this.written.some((k) => (!k.unit || !x.unit || sameDims(k.unit, x.unit)) && !eq(k.v, x.v) && partsOf(k.v).some((p) => eq(p, x.v))));
  }
}

function limitIn(r: Reading, rules: Rules): string | null {
  if (!rules.limits) return null;
  for (const run of r.runs) for (const s of run.sides) {
    const b = breaksLimit(rules.limits, rules.grade, s.trace, s.val);
    if (b) return b;
  }
  return null;
}

/** The first false claim of a line. */
function falseClaim(r: Reading, inVoice = false): LineCheck | null {
  let doubt: LineCheck | null = null;
  for (const run of r.runs) {
    const c = checkRun(run);
    if (c.ok) continue;
    if (c.unsure) {
      if (!inVoice || !run.sides.every((x) => x.plain)) doubt ??= unsure(c.reason);
    } else if (run.cut && r.odd.length) doubt ??= unsure(`The rules do not know "${r.odd[0]}".`);
    else if (run.cut && run.rels.every((x) => x.soft) && run.sides.every((s) => s.plain)) doubt ??= unsure("The rules could not read all of it.");
    else return wrong(c.reason.includes("units are different") ? "unit" : c.chain ? "chain" : "equation", c.reason);
  }
  return doubt;
}

const claims = (r: Reading) => r.runs.filter((x) => x.rels.length > 0);
const sums = (r: Reading) => r.runs.filter((x) => x.rels.length > 0 || x.sides.some((s) => !s.plain));

/** A line on the screen, read on its own. */
export function checkLine(text: string, grade: Rules | number): LineCheck {
  return guard(() => {
    const rules = asRules(grade);
    const toks = lex(text);
    const r = read(toks);
    const f = falseClaim(r);
    if (f?.verdict === "wrong") return f;
    const l = limitIn(r, rules);
    if (l) return wrong("grade", l);
    if (f) return f;
    if (r.odd.length) return unsure(`The rules do not know "${r.odd[0]}".`);
    if (r.unread.length) return unsure(`There is ${r.unread[0]}.`);
    if (!r.numbers.length && !r.den.length) return toks.some((t) => t.t === "op" || (t.t === "rel" && !t.soft)) ? unsure("There is a formula without numbers.") : { verdict: "words" };
    const loose = r.numbers.length - sums(r).reduce((n, run) => n + run.sides.reduce((m, s) => m + s.trace.literals.length, 0), 0);
    if (loose > 0) return unsure(`It names ${r.numbers[0]!.text}, and nothing in the line shows where it comes from.`);
    return right;
  });
}

const COUNTS = new Set(["step", "steps", "way", "ways", "part", "parts", "number", "numbers", "side", "sides", "thing", "things", "question", "questions", "fact", "facts", "corner", "corners"]);
const list = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a.at(-1)}`);

/** What the voice says against what the screen shows at that moment. */
export function checkSay(say: string, show: string, grade: Rules | number): LineCheck {
  return guard(() => {
    const rules = asRules(grade);
    const sayToks = lex(say);
    const s = read(sayToks);
    const w = read(lex(show));
    const known = new Known().addReading(w);
    const spoken = new Known();
    for (const n of s.numbers) spoken.add(n);

    const claimed = new Known();
    for (const run of claims(s)) if (checkRun(run).ok && run.sides.some((side) => !side.plain && known.has(side.val) && side.trace.literals.some((l) => known.has({ v: l.v, unit: l.num.unit })))) for (const side of run.sides) claimed.addSide(side);

    const unsaid = w.numbers.filter((n) => !spoken.has(n));
    const extra = s.numbers.filter((n) => !known.has(n) && !claimed.has(n));
    // "eight" next to a screen that shows 48 may be the ones digit or a slip: only sure when 48 was said as well
    const partly = extra.filter((n) => known.has(n, true));
    const f = falseClaim(s, true);
    const differ = extra.filter((n) => !COUNTS.has(n.next) && !partly.includes(n));
    if (differ.length && unsaid.length) return wrong(unsaid.some((u) => differ.some((d) => eq(u.v, d.v))) ? "unit" : "voice", `The voice says ${list([...new Set(differ.map((n) => n.text))])}. The screen says ${show.trim().replace(/\.$/, "")}.`);
    if (f?.verdict === "wrong") return wrong("voice", `The voice is wrong: ${f.reason}`);
    const other = otherSum(s, w, known);
    if (other) return other;
    const l = limitIn(s, rules);
    if (l) return wrong("grade", l);
    const odd = s.odd[0] ?? relationIn(say, sayToks);
    if (odd) return unsure(`The rules do not know "${odd}".`);
    if (f) return f;
    const open = unsaid.length ? extra : extra.filter((n) => !partly.includes(n));
    if (open.length) return unsure(`The voice says ${list([...new Set(open.map((n) => n.text))])}, which is not on the screen.`);
    const den = s.den.find((d) => !w.numbers.some((n) => n.text.endsWith(`/${d}`) || n.v.d === d));
    if (den) return unsure(`The voice names a part (1/${den}) that is not on the screen.`);
    if (s.unread.length) return unsure(`There is ${s.unread[0]}.`);
    if (!s.numbers.length && !s.den.length) return sayToks.some((t) => t.t === "op") ? unsure("There is a rule without numbers.") : { verdict: "words" };
    if (!w.numbers.length) return unsure("The screen shows no number to compare with.");
    return right;
  });
}

/** The voice uses the numbers on the screen, but with another operation. */
function otherSum(s: Reading, w: Reading, known: Known): LineCheck | null {
  const shown = w.runs.flatMap((r) => r.sides).filter((x) => !x.plain);
  for (const run of s.runs) for (const side of run.sides) {
    if (side.plain || known.has(side.val)) continue;
    const lits = side.trace.literals;
    const match = shown.find((x) => x.trace.literals.length === lits.length && lits.every((l) => x.trace.literals.some((k) => eq(k.v, l.v))));
    if (!match) continue;
    return wrong("voice", `The voice says ${side.text}, which is ${showVal(side)}. The screen says ${match.text}, which is ${showVal(match)}.`);
  }
  return null;
}

/** The stated calculation: the value that the answer must have. For "3/4 > 2/3" that is the first side. */
export function calculationOf(text: string): Side | null {
  try {
    const r = read(lex(text));
    if (r.runs.length !== 1 || r.unread.length || r.odd.length) return null;
    const run = r.runs[0]!;
    if (run.rels.some((x) => x.rel === "≈")) return run.sides.at(-1)!;
    return run.sides[0]!;
  } catch (e) {
    if (e instanceof Refused || e instanceof ZeroDivision) return null;
    throw e;
  }
}

export function checkCalculation(text: string, grade: Rules | number): LineCheck {
  const c = checkLine(text, grade);
  if (c.verdict !== "right") return c.verdict === "words" ? unsure("There is no calculation to work out.") : c;
  return calculationOf(text) ? right : unsure("There is more than one calculation.");
}

const CONSTANTS = [2, 3, 4, 7, 10, 12, 24, 60, 100, 1000].map((n) => frac(n));

/** A question or a short story against the calculation that the lesson states for it. */
export function checkQuestion(question: string, calculation: string, grade: Rules | number): LineCheck {
  return guard(() => {
    const rules = asRules(grade);
    const calc = calculationOf(calculation);
    const toks = lex(question);
    const r = read(toks);
    const odd = r.odd[0] ?? relationIn(question);
    if (odd) return unsure(`The rules do not know "${odd}".`);
    if (!r.numbers.length) return toks.some((t) => t.t === "op") ? unsure("There is a rule without numbers.") : unsure("The question names no number.");
    if (!calc) return unsure("The stated calculation could not be read.");

    // "24 cards shared equally between 6 children" reads as a sum, but only the story rules see what "how many" asks for.
    const direct = /\bhow (many|much) (?!is\b|are\b)/i.test(question) ? [] : sums(r);
    const story = question.length <= 600 ? readStory(question) : null;
    const own = story ?? (direct.length === 1 && direct[0]!.rels.length === 0 && direct[0]!.sides[0]!.trace.literals.length === r.numbers.length ? direct[0]!.sides[0]! : null);
    const lits = calc.trace.literals.map((l) => ({ v: l.v, unit: l.num.unit, text: `${l.v.n < 0n ? "−" : ""}${l.num.text}` }));
    const onlyStory = unmatched(r.numbers, lits);
    const onlyCalc = unmatched(lits, r.numbers);
    // 20 ÷ 4 × 3 uses all of "3/4 of 20"
    const usedInParts = onlyStory.every((n) => !isInt(n.v) && [n.v.n, n.v.d].every((x) => onlyCalc.some((c) => eq(c.v, frac(x)))));
    const differ = onlyStory.length > 0 && onlyCalc.length > 0 && !onlyCalc.some((c) => CONSTANTS.some((k) => eq(k, c.v)));
    const said = `The story says ${list(onlyStory.map((n) => n.text))}. The calculation uses ${list(onlyCalc.map((n) => n.text))}.`;

    if (own) {
      const limit = rules.limits && breaksLimit(rules.limits, rules.grade, own.trace, own.val);
      const s = same(own.val, calc.val);
      const comparison = own.plain;
      if (!s.ok && s.why !== "unknown") return wrong("story", `${onlyStory.length && onlyCalc.length ? said : `The question works out as ${own.text}, which is ${showVal(own)}. The calculation is ${calc.text}, which is ${showVal(calc)}.`}${limit ? ` ${limit}` : ""}`);
      if (limit) return wrong("grade", limit);
      if (!s.ok || (!comparison && onlyStory.length && !usedInParts)) return unsure("The calculation has the right value, but not from the numbers of the question.");
      return right;
    }
    const f = falseClaim(r);
    if (f) return f;
    const l = limitIn(r, rules);
    if (l) return wrong("grade", l);
    if (differ && onlyStory.length === onlyCalc.length && !hasUnknownRelation(question)) return wrong("story", said);
    return unsure("The rules do not know this kind of question, so they cannot tell if the calculation fits it.");
  });
}

const COMPARING = /^(taller|shorter|longer|heavier|lighter|older|younger|bigger|smaller|greater|larger|wider|faster|slower|fewer|colder|warmer|cheaper|less|than)$/;

/** A comparison in words. With tokens given, only one that was not already read as < or >. */
function relationIn(text: string, toks?: Tok[]): string | null {
  if (toks) {
    const t = toks.find((x) => x.t === "word" && COMPARING.test(x.text));
    if (t?.t === "word") return t.text;
    text = text.replace(/\b(more|less|fewer|longer|shorter) than\b/gi, "");
  }
  const m = /\b((?:\w+ times|half|twice) )?as (many|much|long|tall|old|heavy|far|wide|big|fast) as\b|\b(older|younger|taller|heavier|longer|shorter|fewer|less|more) than\b/i.exec(text);
  return m ? m[0].toLowerCase() : null;
}

function unmatched<T extends Named>(a: T[], b: Named[]): T[] {
  const rest = [...b];
  return a.filter((x) => {
    const i = rest.findIndex((y) => same(x, y).ok);
    if (i < 0) return true;
    rest.splice(i, 1);
    return false;
  });
}

const singleValue = (text: string): Side | null => {
  const r = read(lex(text));
  if (r.runs.length !== 1 || r.odd.length || r.unread.length || r.numbers.length !== r.runs[0]!.sides[0]!.trace.literals.length || r.runs[0]!.rels.length) return null;
  return r.runs[0]!.sides[0]!;
};

export function checkAnswer(answer: string, calculation: string, grade: Rules | number): LineCheck {
  return guard(() => {
    const rules = asRules(grade);
    const a = singleValue(answer);
    if (!a) return unsure("The answer is not one number.");
    const c = calculationOf(calculation);
    if (!c) return unsure("The stated calculation could not be read.");
    const run: Run = { sides: [c, a], rels: [{ rel: "=", soft: false }], cut: false, asks: false, labelled: false };
    const ok = checkRun(run);
    if (!ok.ok) return ok.unsure ? unsure(ok.reason) : wrong(ok.reason.includes("units are different") ? "unit" : "answer", ok.reason);
    const l = rules.limits && breaksLimit(rules.limits, rules.grade, a.trace, a.val);
    return l ? wrong("grade", l) : right;
  });
}

/** Exactly one choice may equal the answer, compared by value. Returns one verdict per choice. */
export function checkChoices(choices: string[], answer: string, grade: Rules | number): LineCheck[] {
  const rules = asRules(grade);
  let key: Side | null = null;
  try { key = singleValue(answer); } catch (e) { if (!(e instanceof Refused || e instanceof ZeroDivision)) throw e; }
  const equal: number[] = [];
  const out = choices.map((c, i) => guard(() => {
    const v = singleValue(c);
    if (!v || !key) return unsure(key ? "This choice is not one number." : "The answer is not one number, so the choices cannot be compared.");
    const l = rules.limits && breaksLimit(rules.limits, rules.grade, v.trace, v.val);
    const s = same(v.val, key.val);
    if (s.ok) equal.push(i);
    if (l) return wrong("grade", l);
    return s.ok || s.why !== "unknown" ? right : unsure("The rules cannot compare this choice with the answer.");
  }));
  if (!key) return out;
  const norm = (s: string) => s.replace(/\s+/g, " ").trim();
  const keep = equal.find((i) => norm(choices[i]!) === norm(answer)) ?? equal[0];
  for (const i of equal) if (i !== keep) out[i] = wrong("choices", `Two choices are both right: ${norm(choices[keep!]!)} and ${norm(choices[i]!)}.`);
  if (equal.length === 0 && choices.length && out.every((o) => o.verdict !== "not_checked")) out[0] = wrong("choices", `No choice is equal to the answer ${norm(answer)}.`);
  return out;
}

/** A worked step or a hint: what it claims must be true, and its numbers must come from the question. */
export function checkStep(text: string, p: Pick<Practice, "question" | "calculation" | "answer">, grade: Rules | number, earlier: string[] = [], last = false): LineCheck {
  return guard(() => {
    const alone = checkLine(text, grade);
    if (alone.verdict === "wrong" || alone.verdict === "words") return alone;
    const toks = lex(text);
    const r = read(toks);
    const relation = relationIn(text, toks);
    if (relation) return unsure(`The rules do not know "${relation}".`);
    if (r.odd.length || r.unread.length || (!r.numbers.length && !r.den.length)) return alone;
    const f = falseClaim(r);
    if (f) return f;

    const known = new Known();
    const values = new Known();
    const tryRead = (t: string) => { try { return read(lex(t)); } catch (e) { if (e instanceof Refused || e instanceof ZeroDivision) return null; throw e; } };
    const calc = p.calculation ? calculationOf(p.calculation) : readStory(p.question.slice(0, 600));
    const q = tryRead(p.question);
    if (q) known.addReading(q);
    if (calc) { known.addSide(calc); values.addSide(calc); }
    if (q) values.addReading(q);
    const a = p.answer ? tryRead(p.answer) : null;
    if (a) { known.addReading(a); values.addReading(a); }
    for (const e of earlier) { const x = tryRead(e); if (x && !falseClaim(x)) known.addReading(x); }

    const fine = new Known();
    for (const run of claims(r)) {
      const lits = (s: Side) => s.trace.literals.map((l) => ({ v: l.v, unit: l.num.unit }));
      // 34 + 20 = 54 works out something new from a part of the question. 6 + 8 = 14 uses the whole numbers and must lead somewhere known.
      const anchored = run.sides.some((s) => (s.plain ? values.has(s.val) : lits(s).every((l) => known.has(l, true)) && (values.has(s.val) || lits(s).some((l) => !values.has(l)))));
      if (anchored) for (const s of run.sides) fine.addSide(s);
    }
    const strange = r.numbers.find((n) => !known.has(n, true) && !fine.has(n));
    if (strange) return unsure(`It uses ${strange.text}, which is not in the question or the calculation.`);
    for (const run of sums(r)) {
      const s = run.sides.find((x) => !x.plain);
      if (!s) continue;
      const whole = s.trace.literals.every((l) => values.has({ v: l.v, unit: l.num.unit }));
      if (whole && !run.sides.some((x) => values.has(x.val) || known.has(x.val))) return unsure(`${s.text} is ${showVal(s)}. The stated calculation never reaches that number.`);
    }
    const den = r.den.find((d) => !(q?.numbers ?? []).concat(a?.numbers ?? []).some((n) => n.text.endsWith(`/${d}`) || n.v.d === d));
    if (den) return unsure(`It names a part (1/${den}) that is not in the question.`);
    if (last && a && calc) {
      const end = claims(r).at(-1)?.sides.at(-1);
      const key = a.runs[0]?.sides[0];
      if (end && key && !same(end.val, key.val).ok && !values.has(end.val)) return wrong("steps", `The last step ends at ${showVal(end)}. The answer is ${p.answer.trim()}.`);
    }
    return right;
  });
}

/** What a theme rewrite did to the numbers of a line, or null when every number and unit is unchanged. */
export function checkTheme(core: string, themed: string): string | null {
  const a = read(lex(core)).numbers;
  const b = read(lex(themed)).numbers;
  const strict = (x: Named, y: Named) => (!x.unit === !y.unit) && same(x, y).ok && (!x.unit || !y.unit || x.unit.factor.n * y.unit.factor.d === y.unit.factor.n * x.unit.factor.d);
  const rest = [...b];
  const gone = a.filter((x) => {
    const i = rest.findIndex((y) => strict(x, y));
    if (i < 0) return true;
    rest.splice(i, 1);
    return false;
  });
  if (!gone.length && !rest.length) {
    const ops = (t: string) => lex(t).filter((x): x is Tok & { t: "op" } => x.t === "op").map((x) => x.op).filter((o) => o !== "and" && o !== "of").sort().join(" ");
    return ops(core) === ops(themed) ? null : "The theme rewrite changed the operation.";
  }
  if (gone.length && rest.length) return `The theme rewrite changed ${list(gone.map((n) => n.text))} to ${list(rest.map((n) => n.text))}.`;
  return gone.length ? `The theme rewrite dropped ${list(gone.map((n) => n.text))}.` : `The theme rewrite added ${list(rest.map((n) => n.text))}.`;
}

export const oddWords = (text: string): string[] => {
  const r = read(lex(text));
  const rel = relationIn(text);
  return rel ? [rel, ...r.odd] : r.odd;
};

