import { isCode, isTestSupport } from "../engine/paths.ts";
import type { MeasuredChange, Measurement } from "../engine/measure.ts";
import { type Category, type Policy, partOf, protectedBy, type Right } from "./policy.ts";
import { badness, sentence } from "./sentences.ts";

export interface Rule {
  limit: number;
  minTried: number;
}

export type Verdict = "allowed" | "below the limit" | "too little" | "protected" | "unstable test" | "failing test";

export interface MergeRequest {
  id: string;
  title: string;
  author: string;
  files: string[];
}

export interface PartReport {
  name: string;
  path: string;
  tried: number;
  caught: number;
  timedOut: number;
  low: number;
  verdict: Verdict;
  right: Right;
  why: string;
  through: MeasuredChange[];
  same: { change: MeasuredChange; reason: string }[];
  ignored: number;
  /** Lines that at least one test runs. Shown next to the rest, never used for the right. */
  lines: { covered: number; total: number };
  worst: { change: MeasuredChange; sentence: string } | null;
  touching: number;
}

/** Lower end of the 95 % Wilson interval. */
export function wilsonLow(caught: number, tried: number): number {
  if (tried === 0) return 0;
  const z = 1.96;
  const share = caught / tried;
  const middle = share + (z * z) / (2 * tried);
  const spread = z * Math.sqrt((share * (1 - share)) / tried + (z * z) / (4 * tried * tried));
  return Math.max(0, (middle - spread) / (1 + (z * z) / tried));
}

export function judge(caught: number, tried: number, rule: Rule): "allowed" | "below the limit" | "too little" {
  if (tried < rule.minTried) return "too little";
  return wilsonLow(caught, tried) > rule.limit ? "allowed" : "below the limit";
}

export function furtherCatches(caught: number, tried: number, rule: Rule): number | null {
  for (let more = 0; caught + more <= tried; more += 1) if (judge(caught + more, tried, rule) === "allowed") return more;
  return null;
}

const percent = (share: number) => `${Math.round(share * 100)} %`;

const named = (failing: Measurement["failing"]): string =>
  failing.slice(0, 3).map((test) => `${test.key} (${test.error.split("\n")[0]!.slice(0, 160)})`).join("; ") + (failing.length > 3 ? `; and ${failing.length - 3} more` : "");

export function partReports(measured: Measurement, policy: Policy, requests: MergeRequest[]): PartReport[] {
  const parts = new Map<string, { path: string; changes: MeasuredChange[] }>();
  for (const change of measured.changes) {
    const part = partOf(change.file, policy);
    if (!part) continue;
    const known = parts.get(part.name) ?? { path: part.path, changes: [] };
    known.changes.push(change);
    parts.set(part.name, known);
  }
  const reasons = new Map(policy.sameBehaviour.map((mark) => [mark.change, mark.reason]));
  const inPart = (file: string, name: string) => partOf(file, policy)?.name === name;

  return [...parts].map(([name, { path, changes }]) => {
    const isCaught = (change: MeasuredChange) => change.result === "caught" || change.result === "timed out";
    const same = changes.filter((change) => !isCaught(change) && reasons.has(change.key)).map((change) => ({ change, reason: reasons.get(change.key)! }));
    const counted = changes.filter((change) => isCaught(change) || !reasons.has(change.key));
    const open = counted.filter((change) => !isCaught(change));
    const openIn = (place: string) => open.filter((change) => change.place === place).length;
    const through = open.sort((a, b) => badness(b) - badness(a) || openIn(b.place) - openIn(a.place));
    const [tried, caught] = [counted.length, counted.length - through.length];
    const low = wilsonLow(caught, tried);
    const unstable = measured.unstable.filter((test) => inPart(test.file, name));
    const failing = measured.failing.filter((test) => inPart(test.file, name));
    const category = protectedCategory(changes, policy);
    const verdict: Verdict = category ? "protected" : unstable.length ? "unstable test" : failing.length ? "failing test" : judge(caught, tried, policy.rule);
    const why = {
      allowed: `The tests notice at least ${percent(low)} of wrong changes, above the limit of ${percent(policy.rule.limit)}.`,
      "below the limit": `The tests may notice as few as ${percent(low)} of wrong changes. The limit is ${percent(policy.rule.limit)}.`,
      "too little": `Too little to judge: ${tried} changes tried, ${policy.rule.minTried} are needed.`,
      protected: `On the fixed list (${category}). A person decides, whatever the number says.`,
      "unstable test": `This test gave different results on the same code: ${unstable.map((test) => test.key).join("; ")}.`,
      "failing test": `This fails on the unchanged code: ${named(failing)}.`,
    }[verdict];
    return {
      name, path, tried, caught, low, verdict, why, through, same, timedOut: counted.filter((change) => change.result === "timed out").length,
      lines: {
        covered: Object.entries(measured.lines).reduce((sum, [file, lines]) => sum + (inPart(file, name) ? lines.covered : 0), 0),
        total: Object.entries(measured.lines).reduce((sum, [file, lines]) => sum + (inPart(file, name) ? lines.total : 0), 0),
      },
      ignored: measured.ignored?.filter((file) => inPart(file, name)).length ?? 0,
      right: verdict === "allowed" ? "agents" : "person", worst: through[0] ? { change: through[0], sentence: sentence(through[0]) } : null,
      touching: requests.filter((request) => request.files.some((file) => inPart(file, name))).length,
    } satisfies PartReport;
  }).sort((a, b) => a.name.localeCompare(b.name));
}

function protectedCategory(changes: MeasuredChange[], policy: Policy): Category | null {
  const categories = changes.map((change) => protectedBy(change.file, policy));
  return categories.every((category) => category !== null) ? (categories[0] ?? null) : null;
}

/** A request counts only if every file in it is measured code or a test, in an allowed part, and not on the fixed list. */
export function isCovered(request: Pick<MergeRequest, "files">, allowed: Set<string>, policy: Policy): boolean {
  return request.files.length > 0 && request.files.every((file) => {
    const part = partOf(file, policy);
    return part !== null && allowed.has(part.name) && (isCode(file) || isTestSupport(file)) && protectedBy(file, policy) === null;
  });
}

export interface MissingTest {
  part: string;
  file: string;
  place: string;
  catches: number;
  changes: MeasuredChange[];
  unlocks: number;
}

export interface Step {
  part: string;
  caught: number;
  tried: number;
  needed: number;
  unlocks: number;
  coveredAfter: number;
  tests: MissingTest[];
}

export interface Outlook {
  requests: number;
  covered: number;
  steps: Step[];
  tests: MissingTest[];
}

/** Assumes that one test can cover the open changes of one function. The page says so. */
export function outlook(parts: PartReport[], requests: MergeRequest[], policy: Policy): Outlook {
  const allowed = new Set(parts.filter((part) => part.right === "agents").map((part) => part.name));
  const coveredWith = (names: Set<string>) => requests.filter((request) => isCovered(request, names, policy)).length;
  const covered = coveredWith(allowed);
  const open = parts.filter((part) => part.verdict === "below the limit").map((part) => ({ part, needed: furtherCatches(part.caught, part.tried, policy.rule) })).filter((one) => one.needed !== null) as { part: PartReport; needed: number }[];
  const steps: Step[] = [];
  let now = covered;
  while (open.length > 0) {
    const options = open.map((one) => ({ ...one, unlocks: coveredWith(new Set([...allowed, one.part.name])) - now }));
    options.sort((a, b) => b.unlocks / b.needed - a.unlocks / a.needed || a.needed - b.needed);
    const best = options[0]!;
    open.splice(open.findIndex((one) => one.part === best.part), 1);
    allowed.add(best.part.name);
    now += best.unlocks;
    steps.push({
      part: best.part.name, caught: best.part.caught, tried: best.part.tried, needed: best.needed, unlocks: best.unlocks, coveredAfter: now,
      tests: missingTests(best.part, best.needed, best.unlocks),
    });
  }
  const tests = steps.flatMap((step) => step.tests).sort((a, b) => b.unlocks - a.unlocks);
  return { requests: requests.length, covered, steps, tests };
}

function missingTests(part: PartReport, needed: number, unlocks: number): MissingTest[] {
  const byPlace = new Map<string, MeasuredChange[]>();
  for (const change of part.through) {
    const key = `${change.file}\0${change.place}`;
    byPlace.set(key, [...(byPlace.get(key) ?? []), change]);
  }
  const tests: MissingTest[] = [];
  let left = needed;
  for (const changes of [...byPlace.values()].sort((a, b) => b.length - a.length)) {
    if (left <= 0) break;
    const catches = Math.min(left, changes.length);
    left -= catches;
    tests.push({ part: part.name, file: changes[0]!.file, place: changes[0]!.place, catches, changes, unlocks: (unlocks * catches) / needed });
  }
  return tests;
}

/** The change to show first: the worst one that the next missing test has to notice. */
export function nextChange(view: Outlook, parts: PartReport[]): MeasuredChange | null {
  return view.steps[0]?.tests[0]?.changes[0] ?? parts.find((part) => part.worst)?.worst?.change ?? null;
}

const NUMBERS = ["No", "One", "Two", "Three"];

export function headline(parts: PartReport[], view: Outlook): string {
  const allowed = parts.filter((part) => part.right === "agents").length;
  const share = (count: number) => `${view.requests === 0 ? 0 : Math.round((count / view.requests) * 100)} %`;
  let text = `In ${allowed} of ${parts.length} parts of this repository.`;
  if (view.requests === 0) return `${text} There are no merge requests to compare with.`;
  text += ` That covers ${share(view.covered)} of the last ${view.requests} merge requests.`;
  const ahead = reachable(view, 3);
  if (ahead.tests > 0 && ahead.covered > view.covered) {
    text += ` ${NUMBERS[ahead.tests]} missing ${ahead.tests === 1 ? "test" : "tests"} would make it ${share(ahead.covered)}.`;
  }
  return text;
}

export function reachable(view: Outlook, most: number): { tests: number; covered: number } {
  let tests = 0;
  let covered = view.covered;
  for (const step of view.steps) {
    if (tests + step.tests.length > most) break;
    tests += step.tests.length;
    covered = step.coveredAfter;
  }
  return { tests, covered };
}
