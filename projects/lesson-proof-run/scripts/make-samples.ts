import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import type { Lesson, Limits, Practice } from "../src/proof/types.ts";
import { linesOf, withLines } from "../src/proof/prove.ts";
import { fractionWords as F, upper, words as W } from "./words.ts";

/**
 * Writes the invented sample data: children, the stored answers of the writer (with 11 planted mistakes), the drafts
 * they add up to, and the reserve lessons. Run with: bun run samples
 */
const ROOT = new URL("..", import.meta.url).pathname;

type Vocab = { rect: string; items: string; item: string; boxes: string; box: string; people: string; person: string; who: string; place: string };
const v = (rect: string, item: string, box: string, person: string, who: string, place: string, items = `${item}s`, boxes = `${box}s`, people = `${person}s`): Vocab => ({ rect, items, item, boxes, box, people, person, who, place });
const PLAIN = v("rectangle", "counter", "box", "child", "teacher", "school yard", "counters", "boxes", "children");
const THEMES: Record<string, Vocab> = {
  horses: v("paddock", "apple", "bucket", "rider", "stable keeper", "stable"),
  baking: v("baking tray", "bun", "basket", "helper", "baker", "bakery"),
  space: v("landing pad", "moon rock", "crate", "astronaut", "captain", "space station"),
  football: v("practice pitch", "football card", "pack", "player", "coach", "stadium"),
  animals: v("goat pen", "carrot", "sack", "keeper", "farmer", "farm"),
  trains: v("platform", "parcel", "wagon", "driver", "guard", "station"),
  sea: v("deck", "shell", "net", "diver", "sailor", "harbour"),
  music: v("stage", "drumstick", "case", "drummer", "band leader", "concert hall"),
};

type Body = Pick<Lesson, "blocks" | "practice"> & { limits?: Partial<Limits> };
type Skill = { name: string; make: (n: number[], v: Vocab) => Body };
const block = (id: number, say: string, show: string) => ({ id: `b${id}`, say, show });
const item = (id: number, question: string, choices: (string | number)[], answer: string | number, calculation: string, hint: string, steps: string[]): Practice => ({ id: `p${id}`, question, choices: choices.map(String), answer: String(answer), calculation, hint, steps });
const split = (b: number) => [Math.floor(b / 10) * 10, b % 10] as const;

const frac = (s: string) => s.split("/").map(Number) as [number, number];
const gcd = (a: number, b: number): number => (b ? gcd(b, a % b) : a);
const low = (n: number, d: number) => { const g = gcd(n, d); return d / g === 1 ? String(n / g) : `${n / g}/${d / g}`; };
const minus = (n: number) => (n < 0 ? `−${-n}` : String(n));

const SKILLS: Record<string, Skill> = {
  add: { name: "adding", make: ([a, b, c, d, e, f], v) => {
    const [t, o] = split(d!);
    const [t2, o2] = split(f!);
    return { blocks: [
      block(1, `A ${v.box} holds ${W(a!)} ${v.items}. We put in ${W(b!)} more.`, `${a} + ${b}`),
      block(2, `${upper(W(a!))} plus ${W(b!)} is ${W(a! + b!)}.`, `${a} + ${b} = ${a! + b!}`),
      block(3, `Check it the other way round: ${W(a! + b!)} take away ${W(b!)} is ${W(a!)}.`, `${a! + b!} − ${b} = ${a}`),
    ], practice: [
      item(1, `There are ${c} ${v.items} in the red ${v.box} and ${d} in the blue ${v.box}. How many ${v.items} are there altogether?`, [c! + d!, c! + d! - 10, c! + d! + 1, c! - d! + 5], c! + d!, `${c} + ${d}`, `Start at ${c} and count on ${d} ${v.items}.`, [`${c} + ${t} = ${c! + t}`, `${c! + t} + ${o} = ${c! + d!}`]),
      item(2, `What is ${e} + ${f}?`, [e! + f! + 10, e! + f!, e! + f! - 1], e! + f!, `${e} + ${f}`, `Begin with the ${t2} from ${f}.`, [`${e} + ${t2} = ${e! + t2}`, `${e! + t2} + ${o2} = ${e! + f!}`]),
    ] };
  } },
  subtract: { name: "subtracting", make: ([a, b, c, d, e, f], v) => {
    const [t, o] = split(d!);
    const [t2, o2] = split(f!);
    const last = e! > f! ? [`${e} − ${t2} = ${e! - t2}`, `${e! - t2} − ${o2} = ${e! - f!}`] : [`${e} − ${f} = ${minus(e! - f!)}`];
    return { blocks: [
      block(1, `The ${v.who} has ${W(a!)} ${v.items} and gives away ${W(b!)}.`, `${a} − ${b}`),
      block(2, `${upper(W(a!))} take away ${W(b!)} is ${W(a! - b!)}.`, `${a} − ${b} = ${a! - b!}`),
      block(3, `Check it with a sum: ${W(a! - b!)} plus ${W(b!)} is ${W(a!)}.`, `${a! - b!} + ${b} = ${a}`),
    ], practice: [
      item(1, `The ${v.who} has ${c} ${v.items} and gives away ${d}. How many ${v.items} are left?`, [c! - d! + 10, c! - d!, c! + d!, c! - d! - 1], c! - d!, `${c} − ${d}`, `Start at ${c} ${v.items} and take away ${t} first.`, [`${c} − ${t} = ${c! - t}`, `${c! - t} − ${o} = ${c! - d!}`]),
      item(2, `What is ${e} − ${f}?`, [minus(e! - f!), Math.abs(e! - f!) + 2, e! + f!], minus(e! - f!), `${e} − ${f}`, `Find ${e} on the number line and count back.`, last),
    ] };
  } },
  multiply: { name: "multiplying", make: ([a, b, c, d, e, f, g, h], v) => ({ blocks: [
    block(1, `Look at ${W(a!)} ${v.boxes} with ${W(b!)} ${v.items} in each. ${upper(W(a!))} times ${W(b!)} is ${W(a! * b!)}.`, `${a} × ${b} = ${a! * b!}`),
    block(2, `Here is a fact to know by heart: ${W(g!)} times ${W(h!)} is ${W(g! * h!)}.`, `${g} × ${h} = ${g! * h!}`),
    block(3, `You can turn it round: ${W(b!)} times ${W(a!)} is ${W(a! * b!)} as well.`, `${b} × ${a} = ${a! * b!}`),
  ], practice: [
    item(1, `There are ${c} ${v.boxes} with ${d} ${v.items} in each. How many ${v.items} are there altogether?`, [c! * d!, c! + d!, c! * d! + c!, c! * d! - 2], c! * d!, `${c} × ${d}`, `Think of ${c} rows of ${d} ${v.items}.`, [`${c} × ${d} = ${c! * d!}`]),
    item(2, `There are ${e} ${v.boxes} with ${f} ${v.items} in each. How many ${v.items} are there in total?`, [e! + f!, e! * f! + 1, e! * f!], e! * f!, `${e} × ${f}`, `Think of ${e} rows of ${f} ${v.items}.`, [`${e} × ${f} = ${e! * f!}`]),
  ] }) },
  sharing: { name: "sharing equally", make: ([a, b, c, d, e, f], v) => ({ limits: { division: "even" }, blocks: [
    block(1, `${upper(W(a!))} ${v.items} are shared equally between ${W(b!)} ${v.people}.`, `${a} ÷ ${b}`),
    block(2, `${upper(W(a!))} divided by ${W(b!)} is ${W(a! / b!)}.`, `${a} ÷ ${b} = ${a! / b!}`),
    block(3, `Check it: ${W(b!)} times ${W(a! / b!)} is ${W(a!)}.`, `${b} × ${a! / b!} = ${a}`),
  ], practice: [
    item(1, `${c} ${v.items} are shared equally between ${d} ${v.people}. How many ${v.items} does each ${v.person} get?`, [c! / d!, c! / d! + 1, d!, c! - d!].filter((x, i, l) => l.indexOf(x) === i), c! / d!, `${c} ÷ ${d}`, `How many groups of ${d} are in ${c} ${v.items}?`, [`${d} × ${c! / d!} = ${c}`, `${c} ÷ ${d} = ${c! / d!}`]),
    item(2, `What is ${e} ÷ ${f}?`, [e! / f! - 1, e! / f!, e! / f! + 2], e! / f!, `${e} ÷ ${f}`, `How many groups of ${f} are in ${e}?`, [`${f} × ${e! / f!} = ${e}`, `${e} ÷ ${f} = ${e! / f!}`]),
  ] }) },
  area: { name: "area of rectangles", make: ([a, b, c, d, e, f], v) => ({ blocks: [
    block(1, `The ${v.rect} is ${W(a!)} metres long and ${W(b!)} metres wide.`, `${a} m × ${b} m`),
    block(2, `Multiply the length by the width. ${upper(W(a!))} times ${W(b!)} is ${W(a! * b!)}.`, `${a} × ${b} = ${a! * b!}`),
    block(3, `So the area of the ${v.rect} is ${W(a! * b!)} square metres.`, `${a} m × ${b} m = ${a! * b!} m²`),
  ], practice: [
    item(1, `A ${v.rect} is ${c} metres long and ${d} metres wide. What is its area?`, [`${c! + d!} m²`, `${c! * d!} m²`, `${2 * (c! + d!)} m²`, `${c! * d! + c!} m²`], `${c! * d!} m²`, `${c} m × ${d} m`, `Think of ${c} rows of ${d} tiles.`, [`${c} × ${d} = ${c! * d!}`, `${c} m × ${d} m = ${c! * d!} m²`]),
    item(2, `A ${v.rect} is ${e} metres long and ${f} metres wide. What is its area?`, [`${e! * f!} m²`, `${e! * f! - f!} m²`, `${e! + f!} m²`], `${e! * f!} m²`, `${e} m × ${f} m`, `Think of ${e} rows of ${f} tiles.`, [`${e} m × ${f} m = ${e! * f!} m²`]),
  ] }) },
  perimeter: { name: "perimeter", make: ([a, b, c, d, e, f], v) => ({ blocks: [
    block(1, `The ${v.rect} is ${W(a!)} metres long and ${W(b!)} metres wide. We walk all the way round it.`, `2 × (${a} m + ${b} m)`),
    block(2, `Add the length and the width: ${W(a!)} plus ${W(b!)} is ${W(a! + b!)}.`, `${a} + ${b} = ${a! + b!}`),
    block(3, `Two times ${W(a! + b!)} is ${W(2 * (a! + b!))}. That is ${W(2 * (a! + b!))} metres round the ${v.rect}.`, `2 × ${a! + b!} m = ${2 * (a! + b!)} m`),
  ], practice: [
    item(1, `A ${v.rect} is ${c} metres long and ${d} metres wide. What is its perimeter?`, [`${c! + d!} m`, `${c! * d!} m`, `${2 * (c! + d!)} m`, `${2 * c! + d!} m`], `${2 * (c! + d!)} m`, `2 × (${c} m + ${d} m)`, `Start with ${c} + ${d}.`, [`${c} + ${d} = ${c! + d!}`, `2 × ${c! + d!} = ${2 * (c! + d!)}`]),
    item(2, `A ${v.rect} is ${e} metres long and ${f} metres wide. What is its perimeter?`, [`${2 * (e! + f!)} m`, `${e! + f!} m`, `${2 * (e! + f!) + 2} m`], `${2 * (e! + f!)} m`, `2 × (${e} m + ${f} m)`, `Start with ${e} + ${f}.`, [`${e} + ${f} = ${e! + f!}`, `2 × ${e! + f!} = ${2 * (e! + f!)}`]),
  ] }) },
  "two-step": { name: "two-step stories", make: ([a, b, c, d, e, f], v) => ({ blocks: [
    block(1, `There are ${W(a!)} ${v.boxes} with ${W(b!)} ${v.items} in each. ${upper(W(a!))} times ${W(b!)} is ${W(a! * b!)}.`, `${a} × ${b} = ${a! * b!}`),
    block(2, `Then ${W(c!)} more ${v.items} arrive. ${upper(W(a! * b!))} plus ${W(c!)} is ${W(a! * b! + c!)}.`, `${a! * b!} + ${c} = ${a! * b! + c!}`),
    block(3, `Write a new line for each step. Never put a second sum behind the first answer.`, `${a} × ${b} + ${c} = ${a! * b! + c!}`),
  ], practice: [
    item(1, `There are ${a} ${v.boxes} with ${b} ${v.items} in each. Then ${c} more ${v.items} arrive. How many ${v.items} are there now?`, [a! * b! + c!, a! * b!, a! + b! + c!, a! * b! - c!], a! * b! + c!, `${a} × ${b} + ${c}`, `Find ${a} × ${b} = ${a! * b!} first.`, [`${a} × ${b} = ${a! * b!}`, `${a! * b!} + ${c} = ${a! * b! + c!}`]),
    item(2, `There are ${d} ${v.boxes} with ${e} ${v.items} in each. ${f} ${v.items} are lost. How many ${v.items} are left?`, [d! * e!, d! * e! - f!, d! * e! + f!], d! * e! - f!, `${d} × ${e} − ${f}`, `Find ${d} × ${e} = ${d! * e!} first.`, [`${d} × ${e} = ${d! * e!}`, `${d! * e!} − ${f} = ${d! * e! - f!}`]),
  ] }) },
  remainder: { name: "division with a remainder", make: ([a, b, c, d, e, f], v) => {
    const q = (x: number, y: number) => [Math.floor(x / y), x % y] as const;
    const [q1, r1] = q(a!, b!); const [q2, r2] = q(c!, d!); const [q3, r3] = q(e!, f!);
    return { blocks: [
      block(1, `The ${v.who} has ${W(a!)} ${v.items}. A full ${v.box} holds ${W(b!)}.`, `${a} ÷ ${b}`),
      block(2, `${upper(W(a!))} divided by ${W(b!)} is ${W(q1)} remainder ${W(r1)}.`, `${a} ÷ ${b} = ${q1} r ${r1}`),
      block(3, `Check it: ${W(b!)} times ${W(q1)} is ${W(b! * q1)}. Then ${W(b! * q1)} plus ${W(r1)} is ${W(a!)}.`, `${b} × ${q1} + ${r1} = ${a}`),
    ], practice: [
      item(1, `What is ${c} ÷ ${d}? Write the remainder too.`, [`${q2} r ${r2}`, `${q2 + 1} r ${r2}`, `${q2} r ${r2 + 1}`, `${q2 - 1} r ${r2}`], `${q2} r ${r2}`, `${c} ÷ ${d}`, `Pack ${c} ${v.items} in groups of ${d}. What is left over?`, [`${d} × ${q2} = ${d! * q2}`, `${c} − ${d! * q2} = ${r2}`, `${c} ÷ ${d} = ${q2} r ${r2}`]),
      item(2, `What is ${e} ÷ ${f}? Write the remainder too.`, [`${q3 - 1} r ${r3}`, `${q3} r ${r3}`, `${q3 + 1} r ${r3}`], `${q3} r ${r3}`, `${e} ÷ ${f}`, `Pack ${e} ${v.items} in groups of ${f}. What is left over?`, [`${f} × ${q3} = ${f! * q3}`, `${e} − ${f! * q3} = ${r3}`, `${e} ÷ ${f} = ${q3} r ${r3}`]),
    ] };
  } },
  // a/d + b/d for grade 4; 1/a + 1/b with 2 × a = b for grade 5
  "add-fractions": { name: "adding fractions", make: ([a, b, d, e, f, g, unlike], v) => {
    if (unlike) {
      const p = (x: number) => { const y = 2 * x; return { q: `1/${x} + 1/${y}`, mid: `2/${y} + 1/${y}`, sum: `3/${y}`, end: low(3, y), x, y }; };
      const [m, n, o] = [p(a!), p(b!), p(d!)];
      const say = (z: ReturnType<typeof p>) => `${F(`2/${z.y}`)} plus ${F(`1/${z.y}`)} is ${F(`3/${z.y}`)}`;
      return { blocks: [
        block(1, `The ${v.who} fills ${F(`1/${m.x}`)} of a ${v.box}, then ${F(`1/${m.y}`)} of it.`, m.q),
        block(2, `First we need equal parts. ${upper(F(`1/${m.x}`))} is ${F(`2/${m.y}`)}.`, `1/${m.x} = 2/${m.y}`),
        block(3, `Now add: ${say(m)}.`, `${m.mid} = ${m.sum}`),
      ], practice: [
        item(1, `What is ${n.q}?`, [n.end, `2/${n.x + n.y}`, "3/4", `1/${n.x + n.y}`], n.end, n.q, `Write 1/${n.x} as 2/${n.y} first.`, [`1/${n.x} = 2/${n.y}`, `${n.mid} = ${n.sum}${n.end === n.sum ? "" : ` = ${n.end}`}`]),
        item(2, `The red ${v.box} weighs 1/${o.x} kg and the blue ${v.box} weighs 1/${o.y} kg. What is the total weight?`, [`2/${o.x + o.y} kg`, `${o.end} kg`, `1/${o.y} kg`], `${o.end} kg`, `1/${o.x} kg + 1/${o.y} kg`, `Write 1/${o.x} as 2/${o.y} first.`, [`1/${o.x} = 2/${o.y}`, `${o.mid} = ${o.sum}${o.end === o.sum ? "" : ` = ${o.end}`}`]),
      ] };
    }
    const sum = (x: number, y: number) => `${x + y}/${d}`;
    return { blocks: [
      block(1, `The ${v.who} fills ${F(`${a}/${d}`)} of a ${v.box}, then ${F(`${b}/${d}`)} of it.`, `${a}/${d} + ${b}/${d}`),
      block(2, `${upper(F(`${a}/${d}`))} plus ${F(`${b}/${d}`)} is ${F(sum(a!, b!))}.`, `${a}/${d} + ${b}/${d} = ${sum(a!, b!)}`),
      block(3, `The parts stay the same size. Only the number of parts grows.`, `${a} + ${b} = ${a! + b!}`),
    ], practice: [
      item(1, `The red ${v.box} weighs ${e}/${d} kg and the blue ${v.box} weighs ${f}/${d} kg. What is the total weight?`, [`${sum(e!, f!)} kg`, `${e! + f!}/${2 * d!} kg`, `${e! + f! - 1}/${d} kg`], `${sum(e!, f!)} kg`, `${e}/${d} kg + ${f}/${d} kg`, `The parts are the same size, so add ${e} and ${f}.`, [`${e} + ${f} = ${e! + f!}`, `${e}/${d} + ${f}/${d} = ${sum(e!, f!)}`]),
      item(2, `What is ${g}/${d} + ${b}/${d}?`, [`${g! + b! + 1}/${d}`, `${sum(g!, b!)}`, `${g! + b!}/${2 * d!}`], sum(g!, b!), `${g}/${d} + ${b}/${d}`, `The parts are the same size, so add ${g} and ${b}.`, [`${g}/${d} + ${b}/${d} = ${sum(g!, b!)}`]),
    ] };
  } },
  // pairs a/b and c/d with a/b the larger one, and their common denominators
  compare: { name: "comparing fractions", make: ([a, b, c, d, m, e, f, g, h, k], v) => {
    const over = (x: number, y: number, z: number) => `${(x * z) / y}/${z}`;
    return { blocks: [
      block(1, `Cut the ${v.rect} into equal parts. ${upper(F(`${a}/${b}`))} is ${F(over(a!, b!, m!))}.`, `${a}/${b} = ${over(a!, b!, m!)}`),
      block(2, `${upper(F(`${c}/${d}`))} is ${F(over(c!, d!, m!))}.`, `${c}/${d} = ${over(c!, d!, m!)}`),
      block(3, `So ${F(`${a}/${b}`)} is greater than ${F(`${c}/${d}`)}.`, `${a}/${b} > ${c}/${d}`),
    ], practice: [
      item(1, `Which is greater, ${c}/${d} or ${a}/${b}?`, [`${c}/${d}`, `${a}/${b}`], `${a}/${b}`, `${a}/${b} > ${c}/${d}`, `Cut the ${v.rect} into equal parts first: ${a}/${b} = ${over(a!, b!, m!)}.`, [`${a}/${b} = ${over(a!, b!, m!)}`, `${c}/${d} = ${over(c!, d!, m!)}`, `${over(a!, b!, m!)} > ${over(c!, d!, m!)}`]),
      item(2, `Which is greater, ${e}/${f} or ${g}/${h}?`, [`${e}/${f}`, `${g}/${h}`], `${e}/${f}`, `${e}/${f} > ${g}/${h}`, `Cut the ${v.rect} into equal parts first: ${g}/${h} = ${over(g!, h!, k!)}.`, [`${e}/${f} = ${over(e!, f!, k!)}`, `${g}/${h} = ${over(g!, h!, k!)}`]),
    ] };
  } },
  decimals: { name: "adding decimals", make: ([a, b, c, d, e, f], v) => {
    const m = (x: number) => (x / 100).toFixed(2);
    const say = (x: number) => `${W(Math.floor(x / 100))} point ${String(x % 100).padStart(2, "0").split("").map((y) => W(Number(y))).join(" ")}`;
    return { blocks: [
      block(1, `Add ${say(a!)} and ${say(b!)}. Keep the points in one line.`.replace("in one line", "under each other"), `${m(a!)} + ${m(b!)}`),
      block(2, `${upper(say(a!))} plus ${say(b!)} is ${say(a! + b!)}.`, `${m(a!)} + ${m(b!)} = ${m(a! + b!)}`),
      block(3, `Check it: ${say(a! + b!)} minus ${say(b!)} is ${say(a!)}.`, `${m(a! + b!)} − ${m(b!)} = ${m(a!)}`),
    ], practice: [
      item(1, `A ${v.item} costs $${m(c!)} and a ${v.box} costs $${m(d!)}. How much do they cost altogether?`, [`$${m(c! + d!)}`, `$${m(c! + d! + 100)}`, `$${m(c! + d! - 10)}`], `$${m(c! + d!)}`, `$${m(c!)} + $${m(d!)}`, `Write $${m(d!)} under $${m(c!)}, point under point.`, [`$${m(c!)} + $${m(d!)} = $${m(c! + d!)}`]),
      item(2, `What is ${m(e!)} + ${m(f!)}?`, [m(e! + f! + 10), m(e! + f!), m(e! + f! - 100)], m(e! + f!), `${m(e!)} + ${m(f!)}`, `Write ${m(f!)} under ${m(e!)}, point under point.`, [`${m(e!)} + ${m(f!)} = ${m(e! + f!)}`]),
    ] };
  } },
  "fraction-of": { name: "fraction of a number", make: ([a, b, n, c, d, m, e, f, k], v) => {
    const of = (x: number, y: number, z: number) => [`${z} ÷ ${y} = ${z / y}`, `${x} × ${z / y} = ${(x * z) / y}`];
    return { blocks: [
      block(1, `There are ${W(n!)} ${v.items}. We want ${F(`${a}/${b}`)} of them.`, `${a}/${b} of ${n}`),
      block(2, `${upper(W(n!))} divided by ${W(b!)} is ${W(n! / b!)}.`, `${n} ÷ ${b} = ${n! / b!}`),
      block(3, `${upper(W(a!))} times ${W(n! / b!)} is ${W((a! * n!) / b!)}.`, `${a} × ${n! / b!} = ${(a! * n!) / b!}`),
    ], practice: [
      item(1, `There are ${m} ${v.items}. ${c}/${d} of them are red. How many ${v.items} are red?`, [(c! * m!) / d!, m! / d!, m! - d!], (c! * m!) / d!, `${c}/${d} of ${m}`, `Share ${m} ${v.items} into ${d} equal parts first.`, of(c!, d!, m!)),
      item(2, `What is ${e}/${f} of ${k}?`, [k! / f!, (e! * k!) / f!, k! - e!], (e! * k!) / f!, `${e}/${f} of ${k}`, `Share ${k} into ${f} equal parts first.`, of(e!, f!, k!)),
    ] };
  } },
  percent: { name: "percent of a number", make: ([n, a, b], v) => ({ blocks: [
    block(1, `There are ${W(n!)} ${v.items}. Ten percent of ${W(n!)} is ${W(n! / 10)}.`, `10% of ${n} = ${n! / 10}`),
    block(2, `Five percent of ${W(n!)} is ${W(n! / 20)}.`, `5% of ${n} = ${n! / 20}`),
    block(3, `Fifteen percent is the first amount and the second amount together: ${W(n! / 10)} plus ${W(n! / 20)} is ${W((n! * 3) / 20)}.`, `15% of ${n} = ${n! / 10} + ${n! / 20} = ${(n! * 3) / 20}`),
  ], practice: [
    item(1, `There are ${a} ${v.items}. 15% of them are red. How many ${v.items} are red?`, [(a! * 3) / 20, a! / 10, (a! * 3) / 20 + 2, 15], (a! * 3) / 20, `15% of ${a}`, `Find 10% of ${a} first.`, [`10% of ${a} = ${a! / 10}`, `5% of ${a} = ${a! / 20}`, `${a! / 10} + ${a! / 20} = ${(a! * 3) / 20}`]),
    item(2, `What is 25% of ${b}?`, [b! / 5, b! / 4, b! - 25], b! / 4, `25% of ${b}`, `25% = 1/4`, [`25% of ${b} = ${b} ÷ 4 = ${b! / 4}`]),
  ] }) },
  "below-zero": { name: "numbers below zero", make: ([a, b, c, d, e, f], v) => ({ blocks: [
    block(1, `At the ${v.place} it is ${W(a!)} degrees. It gets ${W(b!)} degrees colder.`.replace(/It gets (.*) degrees colder/, "Then it falls by $1 degrees"), `${a} − ${b}`),
    block(2, `${upper(W(a!))} minus ${W(b!)} is ${W(a! - b!)}.`, `${a} − ${b} = ${minus(a! - b!)}`),
    block(3, `Go back up: ${W(a! - b!)} plus ${W(b!)} is ${W(a!)}.`, `${minus(a! - b!)} + ${b} = ${a}`),
  ], practice: [
    item(1, `At noon the temperature at the ${v.place} is ${c} °C. It falls by ${d} °C. What is the temperature now?`, [`${d! - c!} °C`, `${minus(c! - d!)} °C`, `${c! + d!} °C`], `${minus(c! - d!)} °C`, `${c} − ${d}`, `Count back from ${c}. Do not stop at zero.`.replace(" Do not stop at zero.", " Keep going."), [`${c} − ${d} = ${minus(c! - d!)}`]),
    item(2, `What is ${minus(-e!)} + ${f}?`, [f! + e!, minus(f! - e!), minus(-e! - f!)], minus(f! - e!), `−${e} + ${f}`, `Start at −${e} and count up.`, [`−${e} + ${f} = ${minus(f! - e!)}`]),
  ] }) },
};

/** Core id: skill, grade, numbers of the lesson, numbers of its reserve lesson. */
const CORES: Record<string, [string, number, number[], number[]]> = {
  "add-g2": ["add", 2, [17, 19, 34, 28, 45, 37], [26, 15, 43, 29, 36, 48]],
  "add-g3": ["add", 3, [148, 135, 264, 57, 385, 46], [217, 154, 346, 38, 429, 63]],
  "subtract-g2": ["subtract", 2, [35, 12, 46, 23, 14, 18], [28, 16, 57, 24, 65, 31]],
  "subtract-g3": ["subtract", 3, [152, 34, 183, 47, 240, 65], [164, 28, 171, 36, 250, 74]],
  "multiply-g3": ["multiply", 3, [4, 7, 6, 8, 2, 14, 3, 9], [5, 6, 7, 4, 3, 12, 8, 4]],
  "multiply-g4": ["multiply", 4, [7, 12, 8, 15, 6, 24, 5, 8], [6, 13, 9, 14, 7, 21, 9, 7]],
  "sharing-g3": ["sharing", 3, [18, 3, 24, 6, 35, 5], [20, 4, 27, 3, 42, 7]],
  "area-g3": ["area", 3, [7, 5, 4, 9, 6, 3], [5, 6, 8, 3, 9, 2]],
  "area-g4": ["area", 4, [6, 8, 9, 7, 12, 5], [7, 6, 8, 9, 11, 4]],
  "perimeter-g3": ["perimeter", 3, [6, 4, 9, 5, 12, 7], [8, 3, 7, 6, 11, 5]],
  "two-step-g3": ["two-step", 3, [4, 6, 5, 5, 9, 7], [3, 8, 6, 6, 5, 4]],
  "two-step-g4": ["two-step", 4, [6, 7, 8, 9, 8, 15], [7, 8, 9, 8, 6, 12]],
  "remainder-g4": ["remainder", 4, [29, 4, 38, 5, 47, 6], [31, 5, 43, 8, 52, 7]],
  "add-fractions-g4": ["add-fractions", 4, [1, 2, 5, 2, 2, 1, 0], [2, 3, 6, 1, 4, 1, 0]],
  "add-fractions-g5": ["add-fractions", 5, [4, 3, 5, 0, 0, 0, 1], [2, 5, 6, 0, 0, 0, 1]],
  "compare-g4": ["compare", 4, [3, 4, 2, 3, 12, 5, 6, 3, 4, 12], [2, 3, 1, 2, 6, 3, 4, 5, 8, 8]],
  "decimals-g5": ["decimals", 5, [235, 142, 350, 125, 607, 218], [324, 153, 275, 414, 508, 316]],
  "fraction-of-g5": ["fraction-of", 5, [3, 4, 20, 2, 3, 24, 3, 5, 35], [2, 5, 30, 3, 4, 28, 5, 6, 42]],
  "percent-g6": ["percent", 6, [60, 80, 48], [40, 120, 64]],
  "below-zero-g6": ["below-zero", 6, [3, 8, 4, 9, 7, 5], [2, 6, 5, 11, 9, 4]],
};

const NY = "America/New_York", CH = "America/Chicago", DE = "America/Denver", LA = "America/Los_Angeles";
/** child: core, theme, time zone, start in the child's own time */
const CHILDREN: [string, string, string, string][] = [
  ["add-g2", "horses", CH, "07:30"], ["subtract-g3", "sea", NY, "08:00"], ["area-g4", "space", DE, "07:00"], ["add-g2", "trains", NY, "07:30"],
  ["multiply-g3", "baking", NY, "09:00"], ["compare-g4", "animals", CH, "08:00"], ["area-g4", "horses", NY, "07:00"], ["decimals-g5", "football", LA, "07:00"],
  ["remainder-g4", "sea", NY, "07:00"], ["fraction-of-g5", "music", CH, "07:00"], ["sharing-g3", "animals", NY, "08:30"], ["add-fractions-g5", "baking", NY, "07:00"],
  ["perimeter-g3", "horses", DE, "07:30"], ["add-g3", "space", NY, "07:30"], ["below-zero-g6", "trains", CH, "07:30"], ["two-step-g3", "music", NY, "08:00"],
  ["add-fractions-g4", "football", NY, "10:00"], ["multiply-g3", "sea", LA, "07:30"], ["two-step-g4", "space", NY, "07:00"], ["remainder-g4", "trains", CH, "07:00"],
  ["decimals-g5", "baking", NY, "07:30"], ["area-g3", "animals", CH, "08:30"], ["sharing-g3", "football", NY, "07:30"], ["compare-g4", "music", NY, "08:30"],
  ["subtract-g3", "horses", DE, "08:00"], ["add-g2", "sea", NY, "09:30"], ["multiply-g4", "trains", CH, "07:00"], ["fraction-of-g5", "space", NY, "08:00"],
  ["add-fractions-g4", "animals", CH, "09:00"], ["perimeter-g3", "football", NY, "07:00"], ["subtract-g2", "animals", NY, "08:00"], ["below-zero-g6", "space", DE, "07:00"],
  ["area-g4", "music", NY, "09:00"], ["two-step-g3", "baking", CH, "08:00"], ["multiply-g3", "horses", NY, "08:30"], ["sharing-g3", "trains", LA, "07:00"],
  ["remainder-g4", "football", DE, "09:00"], ["percent-g6", "sea", NY, "08:00"], ["add-fractions-g4", "music", NY, "07:30"], ["decimals-g5", "horses", CH, "08:30"],
];

type Texts = Record<string, string>;
/** The planted mistakes and the stored repairs. Each repair answers one try. */
const CORE_MISTAKES: Record<string, { wrong: Texts; repairs: Texts[] }> = {
  "add-fractions-g5": { wrong: { "p1.choice.3": "2/4" }, repairs: [{ "p1.choice.3": "3/4" }] },
  "two-step-g4": { wrong: { "p1.step.1": "6 × 7 = 42 + 8 = 50" }, repairs: [{ "p1.step.1": "6 × 7 = 42" }] },
  "area-g3": { wrong: { "b3.show": "7 m × 5 m = 35 m" }, repairs: [{ "b3.show": "7 m × 5 m = 35 m²" }] },
  // the first repair makes the screen true and leaves the voice behind
  "multiply-g4": { wrong: { "b2.show": "5 × 8 = 45" }, repairs: [{ "b2.show": "5 × 9 = 45" }, { "b2.say": "Here is a fact to know by heart: five times nine is forty-five." }] },
  "subtract-g2": { wrong: {}, repairs: [{ "p2.question": "What is 18 − 14?", "p2.choice.1": "4", "p2.answer": "4", "p2.calculation": "18 − 14", "p2.step.1": "18 − 14 = 4" }] },
  "percent-g6": { wrong: { "p1.answer": "14" }, repairs: [{ "p1.answer": "12" }] },
};
const THEME_MISTAKES: Record<number, { wrong: Texts; repairs: Texts[] }> = {
  4: { wrong: { "b2.say": "Seventeen plus nineteen is sixty-three." }, repairs: [{ "b2.say": "Seventeen plus nineteen is thirty-six." }] },
  7: { wrong: { "b2.say": "Multiply the length by the width. Six times eight is forty-six." }, repairs: [{ "b2.say": "Multiply the length by the width. Six times eight is forty-eight." }] },
  16: { wrong: { "p2.hint": "Find 5 × 9 = 54 first." }, repairs: [{ "p2.hint": "Find 5 × 9 = 45 first." }] },
  23: { wrong: { "p1.question": "25 football cards are shared equally between 6 players. How many football cards does each player get?" }, repairs: [{ "p1.question": "24 football cards are shared equally between 6 players. How many football cards does each player get?" }] },
  35: { wrong: { "p2.question": "There are 14 foals in the stable. There are twice as many mares as foals. How many mares are there?" }, repairs: [] },
};

const make = (id: string, numbers: number[], vocab: Vocab): Lesson => {
  const [skill, grade] = CORES[id]!;
  const { limits, ...body } = SKILLS[skill]!.make(numbers, vocab);
  return { id, grade, skill: SKILLS[skill]!.name, ...(limits ? { limits } : {}), ...body };
};
/** The theme layer writes the lines that are spoken or read as sentences. */
const isTheme = (id: string) => /\.(say|question|hint)$/.test(id);
const write = (path: string, data: unknown) => writeFileSync(`${ROOT}${path}`, `${JSON.stringify(data, null, 2)}\n`);

for (const d of ["data/writer", "lessons", "reserve"]) rmSync(`${ROOT}${d}`, { recursive: true, force: true });
for (const d of ["data/writer/cores", "data/writer/themes", "lessons", "reserve"]) mkdirSync(`${ROOT}${d}`, { recursive: true });

const repairs: Record<string, Texts[]> = {};
const cores: Record<string, Lesson> = {};
for (const [id, [, , numbers, spare]] of Object.entries(CORES)) {
  const m = CORE_MISTAKES[id];
  cores[id] = m ? withLines(make(id, numbers, PLAIN), m.wrong) : make(id, numbers, PLAIN);
  if (m) repairs[id] = m.repairs;
  write(`data/writer/cores/${id}.json`, cores[id]);
  write(`reserve/${id}.json`, { ...make(id, spare, PLAIN), id: `reserve-${id}` });
}
const children = CHILDREN.map(([core, theme, tz, start], i) => {
  const child = i + 1;
  const id = `child-${String(child).padStart(2, "0")}`;
  const m = THEME_MISTAKES[child];
  const neutral = new Map(linesOf(make(core, CORES[core]![2], PLAIN)).map((l) => [l.id, l.text]));
  // A theme answer holds only the lines that it changes, so a repaired core line is never written over.
  const lines = Object.fromEntries(linesOf(make(core, CORES[core]![2], THEMES[theme]!)).filter((l) => isTheme(l.id) && neutral.get(l.id) !== l.text).map((l) => [l.id, l.text]));
  Object.assign(lines, m?.wrong);
  if (m) repairs[id] = m.repairs;
  write(`data/writer/themes/${id}.json`, { theme, lines });
  write(`lessons/${id}.json`, { ...withLines(cores[core]!, lines), id, child, theme });
  return { child, id, core, grade: CORES[core]![1], skill: SKILLS[CORES[core]![0]]!.name, theme, tz, start };
});
write("data/writer/repairs.json", repairs);
write("data/children.json", children);
console.log(`${children.length} children, ${Object.keys(cores).length} cores, ${new Set(children.map((c) => c.skill)).size} skills, ${new Set(children.map((c) => c.theme)).size} themes`);
