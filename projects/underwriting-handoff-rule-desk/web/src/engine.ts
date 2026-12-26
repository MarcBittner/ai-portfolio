import { FACTS, bands, reasons, routeOf, type Hit } from "./guidelines";
import type { Answers, Doubt, FactId, Facts, Limits, Reading, Route, Rule, Submission, Value } from "./types";

export const readingsOf = (s: Submission, fact: FactId) => s.readings.filter((r) => r.fact === fact);

/** The value the agent goes with: its most confident reading, the first one on a tie. */
export function pick(s: Submission, fact: FactId): Reading | undefined {
  return readingsOf(s, fact).reduce<Reading | undefined>((best, r) => (!best || (r.conf ?? 0) > (best.conf ?? 0) ? r : best), undefined);
}

/** Days between the document's date and the day the submission arrived; undated counts as endlessly old. */
export function ageInDays(s: Submission, r: Reading): number {
  const date = s.docs[r.doc].date;
  return date ? Math.round((Date.parse(s.asOf) - Date.parse(date)) / 86_400_000) : Infinity;
}

export function doubts(s: Submission, fact: FactId, rule: Rule): Doubt[] {
  const reads = readingsOf(s, fact);
  if (!reads.length) return ["missing"];
  const out: Doubt[] = [];
  const conf = pick(s, fact)!.conf;
  if (rule.disagree && new Set(reads.map((r) => r.value)).size > 1) out.push("disagree");
  if (rule.lowConfidence && conf !== null && conf < rule.threshold) out.push("lowConfidence");
  const limit = fact === "losses" ? rule.lossDays : rule.otherDays;
  // A building does not move, so its distance to the coast does not go stale.
  if (rule.stale && fact !== "coast" && reads.every((r) => ageInDays(s, r) > limit)) out.push("stale");
  if (rule.brokerOnly && reads.every((r) => s.docs[r.doc].from === "broker")) out.push("brokerOnly");
  return out;
}

/** Facts whose sources differ while the rule does not watch for that. */
export const unwatched = (s: Submission, rule: Rule): FactId[] =>
  rule.disagree ? [] : FACTS.filter((f) => doubts(s, f, { ...rule, disagree: true }).includes("disagree"));

export interface Candidate {
  value: Value;
  label?: string;
  readings: Reading[];
}

/**
 * What a doubtful fact could turn out to be. Two readings that differ stand for themselves. A fact that no trusted
 * source backs could be anything, so every range the guidelines tell apart is tried.
 */
export function candidates(s: Submission, fact: FactId, rule: Rule, l: Limits): Candidate[] {
  const why = doubts(s, fact, rule);
  const reads = readingsOf(s, fact);
  const values = [...new Set(reads.map((r) => r.value))];
  const read = values.map((value) => ({ value, readings: reads.filter((r) => r.value === value) }));
  if (!why.length) {
    const p = pick(s, fact)!;
    return read.filter((c) => c.value === p.value);
  }
  const unbacked = why.some((d) => d === "missing" || d === "stale" || d === "brokerOnly") || (why.includes("lowConfidence") && reads.length === 1);
  if (!unbacked) return read;
  const rest = bands(fact, l).filter((b) => !values.some(b.holds));
  return [...read, ...rest.map((b) => ({ value: b.sample, label: b.label, readings: [] }))];
}

export interface Option extends Candidate {
  /** The decisions still possible once this is the answer. One entry means the answer settles the file. */
  routes: Route[];
}
export interface AskStep {
  kind: "ask";
  fact: FactId;
  doubts: Doubt[];
  options: Option[];
  decisive: boolean;
}
export interface EndStep {
  kind: "confirm" | "done";
  route: Route;
  hits: Hit[];
}
export type Step = AskStep | EndStep;

const ROUTES: Route[] = ["Quote", "Refer", "Decline"];

/** The decision for every combination of the values the facts could still have. */
class Outcomes {
  private readonly routes: Route[] = [];
  private readonly versions: Facts[] = [];
  private readonly step: number[] = [];

  constructor(private readonly space: Candidate[][], private readonly l: Limits) {
    let n = 1;
    for (const cs of space) {
      this.step.push(n);
      n *= cs.length;
    }
    for (let i = 0; i < n; i++) {
      const f = Object.fromEntries(FACTS.map((fact, j) => [fact, space[j][this.at(i, j)].value])) as Facts;
      this.versions.push(f);
      this.routes.push(routeOf(f, l));
    }
  }
  private at = (i: number, j: number) => Math.floor(i / this.step[j]) % this.space[j].length;

  /** Decisions still possible, or possible if fact j turns out to be its k-th candidate. */
  possible(j = 0, k?: number): Route[] {
    const seen = new Set(this.routes.filter((_, i) => k === undefined || this.at(i, j) === k));
    return ROUTES.filter((r) => seen.has(r));
  }
  /** True when, for some values of the other open facts, changing this one alone changes the decision. */
  matters(j: number): boolean {
    return this.routes.some((r, i) => r !== this.routes[i - this.at(i, j) * this.step[j]]);
  }
  reasons = (route: Route) => reasons(this.versions, route, this.l);
}

/** The next thing the agent does with this file under this rule, given what a person has answered so far. */
export function nextStep(s: Submission, rule: Rule, l: Limits, answers: Answers, confirmed = false): Step {
  const space = FACTS.map((f): Candidate[] => (answers[f] !== undefined ? [{ value: answers[f]!, readings: [] }] : candidates(s, f, rule, l)));
  const open = FACTS.filter((f) => answers[f] === undefined && doubts(s, f, rule).length > 0);
  const all = new Outcomes(space, l);
  const now = all.possible();
  const question = (fact: FactId): AskStep => {
    const j = FACTS.indexOf(fact);
    const options = space[j].map((c, k) => ({ ...c, routes: all.possible(j, k) }));
    return { kind: "ask", fact, doubts: doubts(s, fact, rule), options, decisive: all.matters(j) };
  };

  if (rule.ask === "every" && open.length) return question(open[0]);
  if (rule.ask === "decisive" && now.length > 1) {
    const asks = open.map(question).filter((q) => q.decisive);
    const settles = (q: AskStep) => q.options.filter((o) => o.routes.length === 1).length / q.options.length;
    return asks.reduce((a, b) => (settles(b) > settles(a) ? b : a));
  }
  const route = now[0];
  const confirm = rule.confirmDeclines && route === "Decline" && !Object.keys(answers).length && !confirmed;
  return { kind: confirm ? "confirm" : "done", route, hits: all.reasons(route) };
}

/** What the agent would decide with nobody to ask. null when a missing fact leaves it open. */
export function agentAlone(s: Submission, l: Limits): Route | null {
  const space = FACTS.map((f): Candidate[] => {
    const p = pick(s, f);
    return p ? [{ value: p.value, readings: [p] }] : bands(f, l).map((b) => ({ value: b.sample, readings: [] }));
  });
  const routes = new Outcomes(space, l).possible();
  return routes.length === 1 ? routes[0] : null;
}

export interface Question {
  fact: FactId | "decline";
  decisive: boolean;
}
export interface Replayed {
  id: string;
  questions: Question[];
  alone: Route | null;
  route: Route;
  right: Route;
  wrong: boolean;
  /** The agent alone would have been wrong and a question put it right. */
  saved: boolean;
}

/** Runs an audited file through the rule. A person who is asked gives the answer the audit found. */
export function replay(s: Submission, rule: Rule, l: Limits): Replayed {
  const truth = s.truth!;
  const right = routeOf(truth, l);
  const alone = agentAlone(s, l);
  const answers: Answers = {};
  const questions: Question[] = [];
  let step = nextStep(s, rule, l, answers);
  while (step.kind === "ask") {
    questions.push({ fact: step.fact, decisive: step.decisive });
    answers[step.fact] = truth[step.fact];
    step = nextStep(s, rule, l, answers);
  }
  let route = step.route;
  if (step.kind === "confirm") {
    questions.push({ fact: "decline", decisive: true });
    route = right;
  }
  const wrong = route !== right;
  return { id: s.id, questions, alone, route, right, wrong, saved: !wrong && alone !== null && alone !== right };
}

export interface Tally {
  files: Replayed[];
  wrong: number;
  questions: number;
  idle: number;
  saved: number;
  untouched: number;
}

export function tally(set: Submission[], rule: Rule, l: Limits): Tally {
  const files = set.map((s) => replay(s, rule, l));
  const count = (f: (r: Replayed) => number) => files.reduce((n, r) => n + f(r), 0);
  return {
    files,
    wrong: count((r) => Number(r.wrong)),
    questions: count((r) => r.questions.length),
    idle: count((r) => r.questions.filter((q) => !q.decisive).length),
    saved: count((r) => Number(r.saved)),
    untouched: count((r) => Number(!r.questions.length)),
  };
}

/** Highest true error rate that would still show k or fewer errors in n files one time in twenty. */
export function upperBound(k: number, n: number): number {
  if (k >= n) return 1;
  const atMostK = (p: number) => {
    let term = (1 - p) ** n;
    let sum = term;
    for (let i = 1; i <= k; i++) sum += term *= ((n - i + 1) / i) * (p / (1 - p));
    return sum;
  };
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (atMostK(mid) > 0.05) lo = mid;
    else hi = mid;
  }
  return lo;
}
