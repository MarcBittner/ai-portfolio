import type { Execution, Input } from "./execute";
import { checkRows, dollars, planYear, RULES } from "./rulebook";
import type { Area, Book, Break, KeptTest, Outcome, Person, Plan, Quote, RuleId, Scope } from "./types";

export type State = "break" | "outside" | "intended" | "today" | "fixed" | "same";
export type Verdict = "ship" | "hold" | "unproven" | "broken";

export interface RowState {
  person: Person;
  plan: Plan;
  before: Outcome;
  after: Outcome;
  changed: Area[];
  state: State;
  breaks: Break[];
}

export interface TestResult {
  name: string;
  pass: boolean;
  detail: string;
}

export interface Report {
  verdict: Verdict;
  headline: string;
  reasons: string[];
  own: TestResult[];
  kept: TestResult[];
  book: RowState[];
  edges: RowState[];
  newBreaks: Break[];
  oldBreaks: Break[];
  counts: { people: number; changed: number; broken: number; outside: number; intended: number; edgeBroken: number; exposure: number };
}

export const NOTHING: Scope = { payType: "any", market: "any", planYear: "any", agePricing: "any", areas: [] };

export const AREAS: Record<Area, (keyof Quote)[]> = {
  allowance: ["selfAllowance", "allowance"],
  affordability: ["requiredShare", "affordable", "harbor"],
  payroll: ["employerPays", "deduction", "deductionTax"],
};

const count = (n: number, one = "person", many = "people") => `${n} ${n === 1 ? one : many}`;

function changedAreas(before: Outcome, after: Outcome): Area[] {
  const all = Object.keys(AREAS) as Area[];
  if ("error" in before || "error" in after) return JSON.stringify(before) === JSON.stringify(after) ? [] : all;
  return all.filter((a) => AREAS[a].some((k) => before.quote?.[k] !== after.quote?.[k]));
}

const inScope = (scope: Scope, person: Person, plan: Plan) =>
  (scope.payType === "any" || scope.payType === person.payType) &&
  (scope.market === "any" || scope.market === person.market) &&
  (scope.planYear === "any" || scope.planYear === planYear(plan)) &&
  (scope.agePricing === "any" || scope.agePricing === plan.agePricing);

/** One class breaks a class rule once, whoever is named in it, so the plan is the key there. */
function breakKeys(b: Break, planOf: Map<string, string>): string {
  return b.rule === "ratio" ? `ratio|${planOf.get(b.people[0])}` : `${b.rule}|${b.people.join("+")}`;
}

function compare(people: Person[], plans: Map<string, Plan>, before: Outcome[], after: Outcome[], scope: Scope) {
  const rows = people.map((person, i) => ({ person, plan: plans.get(person.planId)!, before: before[i], after: after[i] }));
  const planOf = new Map(people.map((p) => [p.id, p.planId]));
  const was = checkRows(rows.map((r) => ({ ...r, outcome: r.before })));
  const now = checkRows(rows.map((r) => ({ ...r, outcome: r.after, was: "quote" in r.before && r.before.quote.affordable })));
  const wasKeys = new Set(was.map((b) => breakKeys(b, planOf)));
  const fresh = now.filter((b) => !wasKeys.has(breakKeys(b, planOf))).sort((a, b) => b.gap - a.gap);
  const old = now.filter((b) => wasKeys.has(breakKeys(b, planOf)));

  const index = (list: Break[]) => {
    const m = new Map<string, Break[]>();
    for (const b of list) for (const id of b.people) m.set(id, [...(m.get(id) ?? []), b]);
    return m;
  };
  const [freshBy, oldBy, wasBy] = [index(fresh), index(old), index(was)];
  const states: RowState[] = rows.map((r) => {
    const id = r.person.id;
    const changed = changedAreas(r.before, r.after);
    const allowed = inScope(scope, r.person, r.plan) && changed.every((a) => scope.areas.includes(a));
    const state: State = freshBy.has(id) ? "break"
      : changed.length && !allowed ? "outside"
      : oldBy.has(id) ? "today"
      : wasBy.has(id) ? "fixed"
      : changed.length ? "intended" : "same";
    return { ...r, changed, state, breaks: [...(freshBy.get(id) ?? []), ...(oldBy.get(id) ?? [])] };
  });
  return { states, fresh, old };
}

function show(v: unknown): string {
  return typeof v === "number" ? dollars(v) : v === null ? "none" : String(v);
}

export function judge(input: Input, run: Execution, scope: Scope): Report {
  const empty = { people: input.book.people.length, changed: 0, broken: 0, outside: 0, intended: 0, edgeBroken: 0, exposure: 0 };
  if ("failure" in run)
    return {
      verdict: "broken", headline: run.failure, reasons: ["Nothing was replayed, so nothing is known about this version."],
      own: [], kept: [], book: [], edges: [], newBreaks: [], oldBreaks: [], counts: empty,
    };

  const plans = new Map(input.book.plans.map((p) => [p.id, p]));
  const book = compare(input.book.people, plans, run.base, run.next, scope);
  const edge = compare(input.edges, plans, run.edgeBase, run.edgeNext, scope);

  const own = input.own.map((t, i): TestResult => {
    const got = run.own[i];
    if ("error" in got) return { name: t.name, pass: false, detail: got.error };
    const wrong = (Object.keys(t.expect) as (keyof Quote)[]).filter((k) => got.quote?.[k] !== t.expect[k]);
    return { name: t.name, pass: !wrong.length, detail: wrong.map((k) => `${k}: expected ${show(t.expect[k])}, got ${show(got.quote?.[k])}`).join("; ") };
  });
  const kept = input.kept.map((t, i): TestResult => {
    const rows = t.people.map((person, j) => ({ person, plan: t.plans.find((p) => p.id === person.planId)!, outcome: run.kept[i][j], was: t.rule === "lost" }));
    const bad = checkRows(rows).filter((b) => b.rule === t.rule);
    return { name: t.name, pass: !bad.length, detail: bad[0]?.message ?? "" };
  });

  const having = (rows: RowState[], ...s: State[]) => rows.filter((r) => s.includes(r.state)).length;
  const edgeOutside = having(edge.states, "outside");
  const counts = {
    people: book.states.length,
    changed: book.states.filter((r) => r.changed.length).length,
    broken: having(book.states, "break"),
    outside: having(book.states, "outside"),
    intended: book.states.filter((r) => r.changed.length && (r.state === "intended" || r.state === "fixed" || r.state === "today")).length,
    edgeBroken: having(edge.states, "break"),
    exposure: book.fresh.reduce((sum, b) => sum + b.exposure, 0),
  };
  const newBreaks = [...book.fresh, ...edge.fresh];
  const failed = [...own, ...kept].filter((t) => !t.pass);
  const movedAnywhere = counts.changed > 0 || edge.states.some((r) => r.changed.length);

  const reasons: string[] = [];
  for (const rule of new Set(newBreaks.map((b) => b.rule))) {
    const named = (list: Break[]) => new Set(list.filter((b) => b.rule === rule).flatMap((b) => b.people)).size;
    reasons.push(`${RULES[rule].name}: broken for ${named(book.fresh)} on the census and ${named(edge.fresh)} edge cases.`);
  }
  if (counts.exposure) reasons.push(`Up to ${dollars(counts.exposure)} a year in employer payments is at risk, if the employer has 50 or more full-time staff and each of them claims a premium tax credit.`);
  if (counts.outside || edgeOutside) reasons.push(`${count(counts.outside)} on the census and ${count(edgeOutside, "edge case", "edge cases")} change in a way the scope does not allow.`);
  if (run.unstable.length) reasons.push(`${count(run.unstable.length)} got two different answers when the code saw the same person twice.`);
  for (const t of failed) reasons.push(`Test fails: ${t.name}. ${t.detail}`);
  if (book.old.length) reasons.push(`${count(book.old.length, "rule break", "rule breaks")} in today's code ${book.old.length === 1 ? "is" : "are"} still there. This change did not cause ${book.old.length === 1 ? "it" : "them"}.`);

  let verdict: Verdict = "ship";
  let headline: string;
  if (newBreaks.length) {
    verdict = "hold";
    const source = book.fresh.length ? book.fresh : edge.fresh;
    const rule = biggest(source);
    const n = new Set(source.filter((b) => b.rule === rule).flatMap((b) => b.people)).size;
    headline = book.fresh.length
      ? RULES[rule].headline(count(n))
      : `Nobody on the census breaks a rule, but ${RULES[rule].headline(count(n, "edge case", "edge cases"))}`;
  } else if (run.unstable.length) {
    verdict = "hold";
    headline = "The code does not give the same person the same answer twice.";
  } else if (scope.areas.length && !movedAnywhere) {
    verdict = "unproven";
    headline = "The change does nothing. No person and no edge case gets a different quote.";
  } else if (failed.length) {
    verdict = "hold";
    headline = `${count(failed.length, "test fails", "tests fail")}.`;
  } else if (counts.outside || edgeOutside) {
    verdict = "hold";
    headline = counts.outside ? `${count(counts.outside)} would change outside what this change says it does.` : `${count(edgeOutside, "edge case", "edge cases")} would change outside what this change says it does.`;
  } else {
    headline = movedAnywhere ? `${count(counts.intended)} would change, all as described, and no rule breaks.` : "No quote changes for anyone, as described.";
    if (movedAnywhere && !counts.changed) reasons.push("Only edge cases move. Nobody on this census shows the change working.");
  }
  if (verdict === "ship") reasons.unshift("Own tests, kept tests, the census and the edge cases all agree.");
  return { verdict, headline, reasons, own, kept, book: book.states, edges: edge.states, newBreaks, oldBreaks: [...book.old, ...edge.old], counts };
}

function biggest(list: Break[]): RuleId {
  const n = new Map<RuleId, number>();
  for (const b of list) n.set(b.rule, (n.get(b.rule) ?? 0) + b.people.length);
  return [...n].sort((a, b) => b[1] - a[1])[0][0];
}

export function keepTest(b: Break, book: Book, edges: Person[]): KeptTest {
  const people = [...book.people, ...edges].filter((p) => b.people.includes(p.id));
  const plans = book.plans.filter((p) => people.some((x) => x.planId === p.id));
  const who = b.people.length > 2 ? `${b.people[0]} and ${b.people.length - 1} others` : b.people.join(" and ");
  return { name: `${RULES[b.rule].name}: ${who}`, rule: b.rule, people, plans };
}
