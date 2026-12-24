import { days } from "./dates";
import { plain } from "./read";
import type { Rec } from "./types";

const SHORT = [
  ["william", "bill", "will"], ["robert", "bob", "rob"], ["elizabeth", "liz", "beth", "eliza"], ["margaret", "maggie", "peggy"], ["james", "jim"], ["john", "jack"],
  ["katherine", "kate", "katie", "kathy"], ["richard", "rick", "dick"], ["edward", "ted", "ned"], ["anthony", "tony"], ["alexander", "sasha"], ["michael", "mike"], ["charles", "chuck"],
].map((g) => new Set(g));

const words = new WeakMap<Rec, { given: string[]; surname: string }>();
function wordsOf(r: Rec) {
  let w = words.get(r);
  if (!w) {
    w = { given: [r.name.given, r.name.preferred ?? ""].map((s) => plain(s).split(" ")[0]).filter(Boolean), surname: plain(r.name.surname).split(" ").pop() ?? "" };
    words.set(r, w);
  }
  return w;
}
const given = (r: Rec) => wordsOf(r).given;
const surname = (r: Rec) => wordsOf(r).surname;
const alike = (a: string, b: string) =>
  a === b || SHORT.some((g) => g.has(a) && g.has(b)) || (Math.min(a.length, b.length) >= 3 && (a.startsWith(b) || b.startsWith(a)));

const sameSurname = (a: Rec, b: Rec) => !!surname(a) && surname(a) === surname(b);
const sameGiven = (a: Rec, b: Rec) => given(a).some((x) => given(b).includes(x));
const likeGiven = (a: Rec, b: Rec) => given(a).some((x) => given(b).some((y) => alike(x, y)));

export interface Doubt { a: Rec; b: Rec; why: string }
export interface Matched { groups: Rec[][]; doubts: Doubt[]; apart: string[] }

/** Someone who left and came back has two payroll numbers whose dates do not overlap. */
const cameBack = (a: Rec, b: Rec) => a.src === "payroll" && b.src === "payroll" && !!((a.end && b.start && a.end < b.start) || (b.end && a.start && b.end < a.start));
const clash = (x: Rec[], y: Rec[]) => x.flatMap((a) => y.filter((b) => a.src === b.src && !cameBack(a, b)).map((b) => [a, b] as const))[0];

/**
 * Joins rows into people. Only two agreeing facts join rows without asking, and a join never puts two
 * rows of one system into one person. What rests on a name alone comes back as a doubt.
 */
export function match(recs: Rec[]): Matched {
  const people = recs.filter((r) => !r.shared);
  const owners = new Map<string, Map<string, Set<string>>>();
  for (const r of people) for (const e of r.emails) {
    const bySrc = owners.get(e) ?? new Map<string, Set<string>>();
    bySrc.set(r.src, (bySrc.get(r.src) ?? new Set()).add(plain(`${r.name.given} ${r.name.surname}`)));
    owners.set(e, bySrc);
  }
  const personal = (e: string) => [...owners.get(e)!.values()].every((names) => names.size === 1);

  const buckets = new Map<string, Rec[]>();
  const put = (k: string, r: Rec) => buckets.set(k, [...(buckets.get(k) ?? []), r]);
  for (const r of people) {
    put(`n:${surname(r)}`, r);
    for (const e of r.emails) if (personal(e)) put(`e:${e}`, r);
  }

  const order = new Map(people.map((r, i) => [r.id, i]));
  const pairs = new Map<string, { a: Rec; b: Rec; score: number; why: string }>();
  for (const bucket of buckets.values()) for (let i = 0; i < bucket.length; i++) for (let j = i + 1; j < bucket.length; j++) {
    const [a, b] = [bucket[i], bucket[j]].sort((x, y) => order.get(x.id)! - order.get(y.id)!);
    if (a.id === b.id || pairs.has(`${a.id} ${b.id}`)) continue;
    const mail = a.emails.some((e) => personal(e) && b.emails.includes(e));
    const sur = sameSurname(a, b), exact = sameGiven(a, b), like = exact || likeGiven(a, b);
    let score = 0, why = "";
    if (mail && sur && like) score = 5;
    else if (mail && (sur || exact)) score = 4;
    else if (sur && like && a.src !== b.src && a.src !== "logins" && b.src !== "logins" && a.start && b.start && Math.abs(days(a.start, b.start)) <= 7) score = 3;
    else if (sur && exact && a.src !== b.src && a.division && a.division === b.division) score = 2;
    else if (mail) why = "They share an email address, but the names differ.";
    else if (sur && (a.src === b.src ? exact : like)) why = "The name agrees. No email, start date or division backs it up.";
    else continue;
    pairs.set(`${a.id} ${b.id}`, { a, b, score, why });
  }

  const group = new Map(people.map((r) => [r.id, [r]]));
  const doubts: Doubt[] = [];
  const strong = [...pairs.values()].filter((p) => p.score).sort((p, q) => q.score - p.score || order.get(p.a.id)! - order.get(q.a.id)! || order.get(p.b.id)! - order.get(q.b.id)!);
  for (const { a, b, score } of strong) {
    const x = group.get(a.id)!, y = group.get(b.id)!;
    if (x === y) continue;
    const hit = clash(x, y);
    // One name and division in both systems proves nothing when either system holds that name again there.
    const twin = score === 2 && people.some((r) => r !== a && r !== b && sameSurname(r, a) && sameGiven(r, a) && r.division === a.division && (r.src === a.src || r.src === b.src));
    if (hit || twin) { doubts.push(hit ? { a: hit[0], b: hit[1], why: "One system holds two rows that point to the same person." } : { a, b, why: "Several people of this name are in the same division." }); continue; }
    const joined = [...x, ...y];
    for (const r of joined) group.set(r.id, joined);
  }
  for (const p of pairs.values()) if (!p.score) doubts.push(p);

  const apart: string[] = [], kept = new Map<string, Doubt>();
  for (const d of doubts) {
    const x = group.get(d.a.id)!, y = group.get(d.b.id)!;
    if (x === y || x.every((r) => r.src === "logins") || y.every((r) => r.src === "logins")) continue;
    const both = new Set(x.filter((a) => y.some((b) => b.src === a.src)).map((r) => r.src));
    if (both.size >= 2) { apart.push(`${d.a.name.given} ${d.a.name.surname}`); continue; }
    const k = [order.get(x[0].id)!, order.get(y[0].id)!].sort((m, n) => m - n).join();
    if (!kept.has(k)) kept.set(k, d);
  }
  return { groups: [...new Set(group.values())], doubts: [...kept.values()], apart: [...new Set(apart)] };
}
