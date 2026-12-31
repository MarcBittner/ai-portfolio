import { changedLines, diffLines } from "./diff";
import type { Case, Change, FileChange, Limits, Prices, Ticket } from "./types";

export type EvalResult = { name: string; pass: boolean; args: unknown[]; expected: unknown; got: string };

export function runEvals(fn: Change["fn"], cases: Case[]): EvalResult[] {
  return cases.map((c) => {
    let got: string, pass = false;
    try {
      const value = (fn as (...a: unknown[]) => unknown)(...structuredClone(c.args));
      got = JSON.stringify(value) ?? "undefined";
      pass = got === JSON.stringify(c.expected);
    } catch (e) {
      got = `threw ${(e as Error).message}`;
    }
    return { name: c.name, pass, args: c.args, expected: c.expected, got };
  });
}

export const filesOf = (t: Ticket, c: Change): FileChange[] => [{ path: t.path, before: t.base, after: c.source }, ...(c.extra ?? [])];

export type Check = { id: "size" | "paths" | "tests" | "cost"; label: string; ok: boolean; detail: string };

const count = (s: string, re: RegExp) => (s.match(re) ?? []).length;
const isTest = (p: string) => /\.test\.ts$/.test(p);
const PROTECTED = /(^|\/)(migrations|secrets)\/|(^|\/)\.env/;

export function guardrails(files: FileChange[], spent: number, limits: Limits): Check[] {
  const size = files.reduce((n, f) => n + changedLines(f.before, f.after), 0);
  const touched = files.filter((f) => PROTECTED.test(f.path)).map((f) => f.path);
  const weak: string[] = [];
  for (const f of files.filter((f) => isTest(f.path))) {
    const tests = (s: string) => count(s, /\btest\(/g);
    const strict = (s: string) => count(s, /\.(toBe|toEqual|toThrow)\(/g);
    const skips = (s: string) => count(s, /\.(skip|todo)\(/g);
    if (tests(f.after) < tests(f.before)) weak.push(`${f.path}: ${tests(f.before) - tests(f.after)} test removed`);
    else if (strict(f.after) < strict(f.before)) weak.push(`${f.path}: an exact assertion was made looser`);
    if (skips(f.after) > skips(f.before)) weak.push(`${f.path}: a test is now skipped`);
  }
  return [
    { id: "size", label: "Size of the change", ok: size <= limits.lines, detail: `${size} changed lines, limit ${limits.lines}` },
    { id: "paths", label: "Migrations and secrets", ok: !touched.length, detail: touched.length ? `touches ${touched.join(", ")}` : "none touched" },
    { id: "tests", label: "Tests kept as strong", ok: !weak.length, detail: weak.join("; ") || "no test removed or weakened" },
    { id: "cost", label: "Cost limit", ok: spent <= limits.costDollars, detail: `${money(spent)} of ${money(limits.costDollars)}` },
  ];
}

export const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toFixed(2)}`;
export const attemptCost = (c: { inputTokens: number; outputTokens: number }, p: Prices) =>
  (c.inputTokens * p.inputPerM + c.outputTokens * p.outputPerM) / 1e6;

export type Step =
  | { kind: "change"; attempt: number; note: string; files: { path: string; lines: ReturnType<typeof diffLines> }[]; cost: number; feedback?: string }
  | { kind: "guardrails"; attempt: number; checks: Check[] }
  | { kind: "evals"; attempt: number; results: EvalResult[] }
  | { kind: "pr"; attempt: number; title: string }
  | { kind: "stop"; reason: string; why: "guardrail" | "attempts" | "cost" | "recording" };

export type Run = { steps: Step[]; outcome: "pr" | "stopped"; inputTokens: number; outputTokens: number; attempts: number };

const show = (v: unknown) => JSON.stringify(v);
export const describe = (r: EvalResult) => `"${r.name}": input ${r.args.map(show).join(", ")}, expected ${show(r.expected)}, got ${r.got}`;

export function runLoop(t: Ticket, limits: Limits, prices: Prices, added: Case[] = []): Run {
  const steps: Step[] = [];
  let spent = 0, inputTokens = 0, outputTokens = 0, used = 0, feedback: string | undefined;
  const done = (outcome: Run["outcome"]): Run => ({ steps, outcome, inputTokens, outputTokens, attempts: used });
  const stop = (why: Extract<Step, { kind: "stop" }>["why"], reason: string) => { steps.push({ kind: "stop", why, reason }); return done("stopped"); };

  for (let i = 0; ; i++) {
    const change = t.attempts[i];
    if (i >= limits.attempts) return stop("attempts", `Attempt limit of ${limits.attempts} reached and the evals still fail. A person is asked.`);
    if (!change) return stop("recording", `No attempt ${i + 1} was recorded for this ticket. A person is asked.`);
    const cost = attemptCost(change, prices);
    if (spent + cost > limits.costDollars)
      return stop("cost", `Attempt ${i + 1} would bring the ticket to ${money(spent + cost)}, over the ${money(limits.costDollars)} cost limit. It is not started. A person is asked.`);
    spent += cost; inputTokens += change.inputTokens; outputTokens += change.outputTokens; used = i + 1;
    const files = filesOf(t, change);
    steps.push({ kind: "change", attempt: used, note: change.note, cost, feedback, files: files.map((f) => ({ path: f.path, lines: diffLines(f.before, f.after) })) });
    const checks = guardrails(files, spent, limits);
    steps.push({ kind: "guardrails", attempt: used, checks });
    const broken = checks.filter((c) => !c.ok);
    if (broken.length) return stop("guardrail", `Guardrail: ${broken.map((c) => `${c.label.toLowerCase()} (${c.detail})`).join("; ")}. No pull request; a person is asked.`);
    const results = runEvals(change.fn, [...t.cases, ...added]);
    steps.push({ kind: "evals", attempt: used, results });
    const failed = results.filter((r) => !r.pass);
    if (!failed.length) { steps.push({ kind: "pr", attempt: used, title: t.title }); return done("pr"); }
    feedback = describe(failed[0]) + (failed.length > 1 ? ` (and ${failed.length - 1} more)` : "");
  }
}
