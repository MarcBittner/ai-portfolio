import { type Frac, cmp } from "./fraction.ts";
import { type Num, type Tok, lex } from "./lex.ts";
import { type Side, sideOf } from "./expr.ts";
import { asksForSomethingElse, single } from "./asked.ts";

/**
 * Reads a short word story into a calculation of its own. Every number must be used by a rule, and the question must
 * be one the rules know. Anything else gives null: a person reads it.
 */
export function readStory(question: string): Side | null {
  const nums: Num[] = [];
  const parts: string[] = [""];
  for (const t of lex(question, true)) {
    if (t.t === "num") { nums.push(t); parts[parts.length - 1] += ` #${nums.length - 1}#`; }
    else if (t.t === "word") parts[parts.length - 1] += ` ${t.text}`;
    else if (t.t === "op" && t.op === "-") return null;
    else if (t.t === "stop") { if (t.end) parts.push(""); else parts[parts.length - 1] += " ,"; }
    else return null;
  }
  const sentences = parts.map((p) => p.trim()).filter(Boolean);
  const ask = ASK.exec(sentences.at(-1) ?? "");
  if (!ask) return null;
  const q = ask[0].replaceAll(",", " ").replace(/\s+/g, " ").trim();
  const before = sentences.at(-1)!.slice(0, ask.index).replace(/[ ,]+$/, "").trim();
  const statements = [...sentences.slice(0, -1), ...(before ? [before] : [])]
    .flatMap((s) => s.split(/ , (?:and )?then /))
    .map((s) => s.replaceAll(" ,", "").trim())
    .filter(Boolean);
  if (statements.some((s) => UNKNOWN.test(s)) || UNKNOWN.test(q.replace(/^which .*? is (bigger|smaller)/, ""))) return null;

  const facts: Fact[] = [];
  for (const s of statements) {
    const f = factsIn(s, nums);
    if (!f) return null;
    facts.push(...f);
  }
  const inQuestion = [...q.matchAll(/#(\d+)#/g)];
  let known: string = q;
  if (inQuestion.length) {
    const f = factFromQuestion(q);
    if (!f) return null;
    if (f.countOf !== undefined && !facts.some((x) => x.f === "each")) {
      const each = priceOfOne(facts, statements, q, f.countOf);
      if (!each) return null;
      facts.splice(0, 1, each);
    }
    facts.push(...f.facts);
    known = f.rest;
  }
  if (new Set(facts.flatMap((f) => f.n)).size !== nums.length) return null;
  if (known !== "larger" && known !== "smaller" && asksForSomethingElse({ facts, statements, question: q })) return null;
  const toks = plan(facts, known, nums);
  if (!toks) return null;
  try { return sideOf(toks); } catch { return null; }
}

/** Words that carry a relation or an amount the rules do not know. */
const UNKNOWN = /\b(as (many|much|long|tall|old|heavy|far|big|wide|fast) as|times as|than|older|younger|both|except|some|few|several|rest|others?|if|average|half|not|empty|instead|already|before|yesterday|only|extra|equal to|same|another|again|returns?|back|until|minutes? later|every other|spare|cheaper|dearer|off|discount|sale|longer|shorter|taller|heavier|lighter|bigger|smaller|wider|faster|slower)\b/;
export const hasUnknownRelation = (text: string) => UNKNOWN.test(text.toLowerCase());
const ASK = /\b(how (many|much|long|far|heavy)|what (is|are|was|will|fraction|number)|which)\b.*$/;

type Fact =
  | { f: "have"; n: [number]; }
  | { f: "groups"; n: [number, number] }
  | { f: "each"; n: [number] }
  | { f: "more" | "fewer"; n: [number] }
  | { f: "share"; n: [number, number] }
  | { f: "shareBy"; n: [number] }
  | { f: "rect"; n: [number, number] }
  | { f: "part"; n: [number] | [number, number] };

const N = "#(\\d+)#";
const W = "(?: [a-z']+)";
const re = (s: string) => new RegExp(`^${s}$`);
const LOSE = "(?:gives?|gave|loses?|lost|eats?|ate|uses?|used|sells?|sold|spends?|spent|breaks?|broke|removes?|removed|takes?|took|throws?|threw|cuts?|cut|pours?|poured|drinks?|drank)";
const GONE = "(?:leave|leaves|left|fly away|flew away|go home|went home|get off|gets? off|got off|swim away|swam away|run away|ran away|walk away|are eaten|were eaten|are sold|were sold|are used|were used|are lost|were lost|are given away|were given away|are taken away|were taken away|go away|went away|roll away|melt|melted|are taken|are broken|break|fall off|fell off|pop|falls? off)";
const GAIN = "(?:arrives?|arrived|come|comes|came|joins?|joined|gets? on|got on|are added|were added|land|landed)";
const SPLIT = "(?:shares?|shared|splits?|split|divides?|divided|deals?|dealt|puts?|packs?|packed|sorts?|sorted)";
const INTO = "(?:between|among|into|in|onto|to|by)";
const EVEN = "(?: equally| evenly| fairly)?";

function factsIn(s: string, nums: Num[]): Fact[] | null {
  if (!s.includes("#")) return MEANINGFUL.test(s) ? null : [];
  const n = (m: RegExpExecArray, ...i: number[]) => i.map((k) => Number(m[k]));
  let m: RegExpExecArray | null;
  const isPart = (i: number) => nums[i]!.den !== null || nums[i]!.text.includes("%") || /per ?cent/.test(nums[i]!.text);

  if ((m = re(`.*?${N}${W}* long and${W}{0,3} ${N}${W}* wide`).exec(s)) || (m = re(`.*?${N}${W}* wide and${W}{0,3} ${N}${W}* long`).exec(s)) || (m = re(`.*?sides of ${N} and ${N}`).exec(s)) || (m = re(`.*?${N} by ${N}`).exec(s)))
    return [{ f: "rect", n: n(m, 1, 2) as [number, number] }];

  if ((m = re(`(?:the |a |an )?.*?${N}${W}{0,4} (?:is |are |were |was )?${SPLIT}${W}?${EVEN} ${INTO}${W}{0,2} ${N}${W}{0,4}`).exec(s)) || (m = re(`.*?${SPLIT} ${N}${W}{0,4}?${EVEN} ${INTO}${W}{0,2} ${N}${W}{0,4}`).exec(s)))
    return /\beach\b/.test(s) && !/\bwith|of\b/.test(s) ? null : [{ f: "share", n: n(m, 1, 2) as [number, number] }];
  if ((m = re(`(?:they|these|it)(?: are| is| were)? ${SPLIT}${W}?${EVEN} ${INTO}${W}{0,2} ${N}${W}{0,4}`).exec(s)) || (m = re(`.*?${SPLIT} (?:them|these|it)${EVEN} ${INTO}${W}{0,2} ${N}${W}{0,4}`).exec(s)))
    return [{ f: "shareBy", n: n(m, 1) as [number] }];

  if ((m = re(`(?:about |exactly )?${N} (?:of )(?:the|these|them)${W}{0,4}`).exec(s)) && isPart(Number(m[1])) && !/\b(left|gone)\b/.test(s)) return [{ f: "part", n: n(m, 1) as [number] }];
  if ((m = re(`.*?${N} of (?:the )?${N}${W}{0,6}`).exec(s)) && isPart(Number(m[1])) && !new RegExp(LOSE).test(s)) return [{ f: "part", n: n(m, 1, 2) as [number, number] }];

  if (!/\beach\b.*\beach\b/.test(s)) {
    if (
      (m = re(`.*?${N}${W}{1,3}? (?:each|every one)(?: of them)? (?:holds?|has|have|with|costs?|needs?|weighs?|gets?|carries|carry|makes?|eats?|contains?|picks?|scores?|is|are|of)${W}{0,2}? ${N}${W}{0,4}`).exec(s)) ||
      (m = re(`.*?${N}${W}{1,3}? (?:with|hold|holds|have|has|of|carry|contain|cost|costs|pick|score|weigh|need|eat|get)${W}{0,1}? ${N}${W}{0,3} (?:each|in each|on each|in every|on every)${W}{0,2}`).exec(s)) ||
      (m = re(`.*?${N} (?:equal |full )?[a-z]+ of ${N}${W}{0,4}`).exec(s))
    ) return isPart(Number(m[1])) || isPart(Number(m[2])) ? null : [{ f: "groups", n: n(m, 1, 2) as [number, number] }];
    if ((m = re(`(?:and )?(?:each|every|one)${W}{1,4}? ${N}${W}{0,4}`).exec(s)) || (m = re(`.*?${N}${W}{0,3} (?:in|on|for|to|inside|at) (?:each|every)${W}{1,2}`).exec(s))) return new RegExp(`\\b${LOSE}\\b`).test(s) && !/\b(uses?|eats?)\b/.test(s) ? null : [{ f: "each", n: n(m, 1) as [number] }];
  }
  if (/\beach|every\b/.test(s)) return null;

  if ((m = re(`(?:then |later |next |and )?.*?${N} more${W}{0,8}`).exec(s)) && !/\bneeds?\b/.test(s)) return [{ f: "more", n: n(m, 1) as [number] }];
  if ((m = re(`(?:then |later |next |and )?${N}${W}{0,3} ${GAIN}${W}{0,4}`).exec(s))) return [{ f: "more", n: n(m, 1) as [number] }];
  if ((m = re(`(?:then |later |next |and )?${N}(?: of)?(?: the| them| these)?${W}{0,3}? ${GONE}${W}{0,4}`).exec(s)) && !isPart(Number(m[1]))) return [{ f: "fewer", n: n(m, 1) as [number] }];
  if ((m = re(`[a-z']+${W}{0,4} (?:falls?|fell|drops?|dropped|goes down|went down)(?: by)? ${N}${W}{0,2}`).exec(s))) return [{ f: "fewer", n: n(m, 1) as [number] }];
  if ((m = re(`[a-z']+${W}{0,4} (?:rises?|rose|goes up|went up)(?: by)? ${N}${W}{0,2}`).exec(s))) return [{ f: "more", n: n(m, 1) as [number] }];

  if ((m = re(`[a-z']+${W}{0,4} ${N} (?:colder|cooler|warmer|hotter)${W}{0,3}`).exec(s))) return [{ f: /colder|cooler/.test(s) ? "fewer" : "more", n: n(m, 1) as [number] }];

  const lose = re(`(.*?\\b)${LOSE}(?: away| out| up)? ${N}${W}{0,6}`).exec(s);
  if (lose) {
    const had = re(`.*?${HAVE}${W}{0,2}? ${N}${W}{0,3}? and`).exec(lose[1]!.trim());
    const own: Fact = { f: "fewer", n: [Number(lose[2])] };
    if (isPart(Number(lose[2]))) return null;
    if (!lose[1]!.includes("#")) return [own];
    return had ? [{ f: "have", n: [Number(had[1])] }, own] : null;
  }
  // Two or more amounts of the same kind in one sentence: "35 in the morning and 28 in the afternoon".
  if ((m = re(`.*?\\b(?:${HAVE}|costs?|weighs?|is|walks?|runs?|rides?|drives?)${W}{0,2}? ${N}${W}{0,6}?(?: and${W}{0,6}? ${N}${W}{0,6})?`).exec(s)) || (m = re(`(?:a |an |the )?${W}{0,3}? ?${N}${W}{0,6}?(?: and${W}{0,3}? ${N}${W}{0,6})?`).exec(s))) {
    const ids = [m[1], m[2]].filter((x) => x !== undefined).map(Number);
    if ([...s.matchAll(/#/g)].length !== ids.length * 2 || ids.some(isPart) && ids.length < 2) { if (ids.length !== 1 || !s.includes("#") ) return null; }
    return ids.map((i) => ({ f: "have", n: [i] }) as Fact);
  }
  return null;
}
const HAVE = "(?:has|have|had|there (?:are|were|is|was)|starts? with|started with|picks?|picked|bakes?|baked|collects?|collected|makes?|made|buys?|bought|counts?|counted|finds?|found|reads?|scores?|scored|sees?|saw|plants?|planted|carries|carry|holds?|sells?|paints?|draws?|packs?|catches|caught|sits?|sit|graze|swim|play|are|is|gets?|got|rides?|rode|travels?|runs?|walks?|jumps?)";
/** A sentence without a number that still changes the story. */
const MEANINGFUL = /\b(each|every|equally|more|fewer|away|left|lost|gave|gives)\b/;

/** "A ticket costs $7. How much do 6 tickets cost?" The $7 is for each ticket, when the question counts the same thing. */
function priceOfOne(facts: Fact[], statements: string[], q: string, count: number): Fact | null {
  const only = facts.length === 1 && facts[0]!.f === "have" ? facts[0]!.n[0] : undefined;
  if (only === undefined) return null;
  const one = statements.map((s) => re(`(?:an?|one|the)((?: [a-z']+){1,3}) (?:costs?|weighs?|holds?|has|needs?|contains?|carries|eats?) #${only}#${W}{0,3}`).exec(s)).find(Boolean)?.[1];
  const many = new RegExp(`#${count}#((?: [a-z']+){1,3})`).exec(q)?.[1]?.trim().split(" ").map(single);
  return one && many?.includes(single(one.trim().split(" ").at(-1)!)) ? { f: "each", n: [only] } : null;
}

/** countOf: the question itself says how many things it asks about. */
function factFromQuestion(q: string): { facts: Fact[]; rest: string; countOf?: number } | null {
  let m: RegExpExecArray | null;
  if ((m = re(`what (?:is|number is) ${N} of ${N}${W}{0,4}`).exec(q)) || (m = re(`how (?:many|much)${W}{0,4} is ${N} of ${N}${W}{0,4}`).exec(q))) return { facts: [{ f: "part", n: [Number(m[1]), Number(m[2])] }], rest: "part" };
  if ((m = re(`how (?:many|much)(?:${W}{0,4}) (?:are there |is there |are |is )?in(?: all)? ${N} (?:equal |full )?[a-z]+ of ${N}${W}{0,4}`).exec(q))) return { facts: [{ f: "groups", n: [Number(m[1]), Number(m[2])] }], rest: "how many altogether" };
  if ((m = re(`which(?:${W}{0,4}) is (greater|bigger|larger|more|smaller|less)${W}{0,1} ,? ?${N} or ${N}`).exec(q)) || (m = re(`which is (greater|bigger|larger|more|smaller|less)${W}{0,1} ${N} or ${N}`).exec(q))) return { facts: [{ f: "have", n: [Number(m[2])] }, { f: "have", n: [Number(m[3])] }], rest: /smaller|less/.test(m[1]!) ? "smaller" : "larger" };
  if ((m = re(`(what is the (?:area|perimeter)) of${W}{1,4} ${N} by ${N}`).exec(q))) return { facts: [{ f: "rect", n: [Number(m[2]), Number(m[3])] }], rest: m[1]! };
  if ((m = re(`(how (?:many|much)${W}{1,8}) in ${N} (?:boxes|bags|rows|groups|packs|teams|days|weeks|hours|trays|baskets|jars|tables|crates|wagons|tanks|stalls)`).exec(q)) || (m = re(`(how (?:many|much)${W}{0,2}? (?:do|does|will|would)) ${N}${W}{1,3} (?:hold|have|cost|need|weigh|carry|eat)(?: altogether| in total| in all)?`).exec(q))) return { facts: [{ f: "have", n: [Number(m[2])] }], rest: "how many altogether", countOf: Number(m[2]) };
  return null;
}

/** Turns the facts into tokens of one calculation, or null when they do not fit the question. */
function plan(facts: Fact[], q: string, nums: Num[]): Tok[] | null {
  const num = (i: number): Tok => nums[i]!;
  const op = (o: "+" | "-" | "×" | "÷" | "of"): Tok => ({ t: "op", op: o });
  const left = /\b(left|remain|remaining|still)\b/.test(q);
  const change = facts.filter((f) => f.f === "more" || f.f === "fewer");
  const base = facts.filter((f) => f.f !== "more" && f.f !== "fewer");
  const total = /\b(altogether|in total|in all|now|total|at the end|does .* have|do .* have|are there|are in|is there|will there be|does it cost|do they cost|cost|need|temperature)\b/.test(q);
  const each = /\b(each|every|one)\b/.test(q);
  const kinds = base.map((f) => f.f).join();
  const amount = (i: number): Frac => nums[i]!.v;
  const withChanges = (core: Tok[]): Tok[] | null => {
    if (left && !change.some((f) => f.f === "fewer")) return null;
    if (!left && !total) return null;
    if (change.length && facts.findIndex((f) => f === change[0]) < facts.findIndex((f) => f === base.at(-1))) return null;
    return change.reduce((acc, f) => [...acc, op(f.f === "more" ? "+" : "-"), num(f.n[0]!)], core);
  };

  if (kinds === "rect") {
    const [l, w] = base[0]!.n as [number, number];
    if (change.length) return null;
    if (/\barea\b/.test(q)) return [num(l), op("×"), num(w)];
    if (/\b(perimeter|all the way (a)?round|distance (a)?round)\b/.test(q)) return [TWO, op("×"), { t: "open" }, num(l), op("+"), num(w), { t: "close", unit: null }];
    return null;
  }
  if (kinds === "part" || kinds === "have,part") {
    if (change.length || left || (kinds === "part" && base[0]!.n.length !== 2) || (kinds === "have,part" && base[1]!.n.length !== 1)) return null;
    const [f, of] = kinds === "part" ? base[0]!.n : [base[1]!.n[0], base[0]!.n[0]];
    return [num(f!), op("of"), num(of!)];
  }
  if (q === "larger" || q === "smaller") {
    if (kinds !== "have,have" || change.length) return null;
    const [a, b] = [base[0]!.n[0], base[1]!.n[0]];
    const c = cmp(amount(a!), amount(b!));
    return c === 0 ? null : [num((c > 0) === (q === "larger") ? a! : b!)];
  }
  if (kinds === "share" || kinds === "have,shareBy") {
    if (change.length || left || !(each || /\bhow many [a-z ]+(are there|does|do|will|can|be|needed|are)\b/.test(q)) || /altogether|in total|in all/.test(q)) return null;
    const [a, b] = kinds === "share" ? base[0]!.n : [base[0]!.n[0], base[1]!.n[0]];
    return [num(a!), op("÷"), num(b!)];
  }
  if (each) return null;
  if (kinds === "groups") return withChanges([num(base[0]!.n[0]!), op("×"), num(base[0]!.n[1]!)]);
  if (kinds === "have,each" || kinds === "each,have") return withChanges([num(base[0]!.n[0]!), op("×"), num(base[1]!.n[0]!)]);
  if (base.every((f) => f.f === "have") && base.length) {
    if (/\bhow (many|much) (more|further|longer)\b|\bdifference\b/.test(q)) {
      if (base.length !== 2 || change.length) return null;
      const [a, b] = [base[0]!.n[0]!, base[1]!.n[0]!];
      return cmp(amount(a), amount(b)) >= 0 ? [num(a), op("-"), num(b)] : [num(b), op("-"), num(a)];
    }
    if (base.length === 1 && !change.length) return null;
    if (base.length > 1 && !left && !SUM.test(q)) return null;
    return withChanges(base.flatMap((f, i) => (i ? [op("+"), num(f.n[0]!)] : [num(f.n[0]!)])));
  }
  return null;
}

const SUM = /\b(altogether|in total|in all|total|cost|are there|is there|does .* have|do .* have)\b/;
const TWO: Tok = { t: "num", v: { n: 2n, d: 1n }, text: "2", form: "int", places: 0, den: null, unit: null };
