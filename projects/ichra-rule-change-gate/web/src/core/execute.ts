import { transform } from "sucrase";
import { AGE_CURVE } from "./curve";
import type { Book, KeptTest, Outcome, OwnTest, Person, Plan, Quote, Tables } from "./types";

export interface Input {
  base: string;
  code: string;
  book: Book;
  edges: Person[];
  own: OwnTest[];
  kept: KeptTest[];
}

export interface Answers {
  base: Outcome[];
  next: Outcome[];
  edgeBase: Outcome[];
  edgeNext: Outcome[];
  own: Outcome[];
  kept: Outcome[][];
  /** Ids of people who got two different answers from the same code. */
  unstable: string[];
}

export type Execution = { failure: string } | Answers;

type QuoteMonth = (person: Person, plan: Plan, tables: Tables) => Quote;

const HIDDEN = ["self", "globalThis", "postMessage", "fetch", "XMLHttpRequest", "WebSocket", "importScripts", "indexedDB"];
const text = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function compile(code: string): QuoteMonth {
  let js: string;
  try {
    js = transform(code, { transforms: ["typescript", "imports"] }).code;
  } catch (e) {
    const m = /(?:.*?: )?(.*) \((\d+):\d+\)/.exec(text(e));
    throw new Error(m ? `Line ${m[2]}: ${m[1]}` : text(e));
  }
  const exports: Record<string, unknown> = {};
  const require = (name: string) => {
    throw new Error(`"${name}" cannot be imported here. The rule must stand on its own.`);
  };
  new Function("exports", "require", ...HIDDEN, js)(exports, require);
  if (typeof exports.quoteMonth !== "function") throw new Error("There is no exported function named quoteMonth.");
  return exports.quoteMonth as QuoteMonth;
}

function answer(fn: QuoteMonth, person: Person, plan: Plan): Outcome {
  const tables: Tables = { ageCurve: AGE_CURVE.slice() };
  try {
    return { quote: structuredClone(fn(Object.freeze({ ...person }), Object.freeze({ ...plan }), tables)) };
  } catch (e) {
    return { error: text(e) };
  }
}

export function execute(input: Input): Execution {
  const plans = new Map(input.book.plans.map((p) => [p.id, p]));
  const all = (fn: QuoteMonth, people: Person[]) => people.map((p) => answer(fn, p, plans.get(p.planId)!));
  // Today's answers come first: the proposed code could change a shared built-in.
  const today = compile(input.base);
  const base = all(today, input.book.people);
  const edgeBase = all(today, input.edges);

  let fn: QuoteMonth;
  try {
    fn = compile(input.code);
  } catch (e) {
    return { failure: text(e) };
  }
  const next = all(fn, input.book.people);
  const edgeNext = all(fn, input.edges);
  const own = input.own.map((t) => answer(fn, t.person, t.plan));
  const kept = input.kept.map((t) => t.people.map((p) => answer(fn, p, t.plans.find((x) => x.id === p.planId)!)));

  // Backwards, and twice in a row: a counter that flips every call would line up with one more plain pass.
  const unstable: string[] = [];
  for (let i = input.book.people.length - 1; i >= 0; i--) {
    const person = input.book.people[i];
    const first = JSON.stringify(next[i]);
    const repeats = [person, person].map((p) => JSON.stringify(answer(fn, p, plans.get(p.planId)!)));
    if (repeats.some((r) => r !== first)) unstable.push(person.id);
  }
  return { base, next, edgeBase, edgeNext, own, kept, unstable };
}
