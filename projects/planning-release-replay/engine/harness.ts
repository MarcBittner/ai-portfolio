import { RULES, expected, type Case, type Data, type Figures, type Rule } from "./reference.js";

export type Suite = "smoke" | "full";
export type Difference = { line: string; expected: number | null; got: number | null };
export type Outcome = { case: Case; differences: Difference[] };

const unique = <T>(xs: T[]): T[] => [...new Set(xs)];

export const customers = (data: Data): string[] => unique(data.entity.map((e) => e.customer));
export const months = (data: Data): string[] => unique(data.fx.map((f) => f.month)).sort();

export function generate(data: Data, suite: Suite): Case[] {
  const rules: Rule[] = suite === "smoke" ? ["revenue"] : RULES;
  const when = suite === "smoke" ? months(data).slice(0, 1) : months(data);
  return customers(data).flatMap((customer) => rules.flatMap((rule) => when.map((month) => ({ customer, rule, month }))));
}

export function parseCase(data: Data, text: string): Case | string {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    return 'field "case" is not valid JSON';
  }
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return 'field "case" must be one JSON object';
  const given = raw as Record<string, unknown>;
  const known: Record<string, string[]> = { customer: customers(data), rule: RULES, month: months(data) };
  const extra = Object.keys(given).find((k) => !(k in known));
  if (extra !== undefined) return `field "${extra.slice(0, 40)}" is not part of a case. A case never carries its own expected number`;
  for (const [field, values] of Object.entries(known)) {
    if (!values.includes(given[field] as string)) return `field "${field}" must be one of: ${values.join(", ")}`;
  }
  return given as Case;
}

export function compare(data: Data, c: Case, got: Figures): Outcome {
  const want = expected(data, c);
  const differences = unique([...Object.keys(want), ...Object.keys(got)])
    .filter((line) => want[line] !== got[line])
    .map((line) => ({ line, expected: want[line] ?? null, got: got[line] ?? null }));
  return { case: c, differences };
}

export type Runner = (changes: string[], cases: Case[]) => Promise<{ results: Figures[]; sql: Record<Rule, string> }>;

export async function replay(data: Data, run: Runner, changes: string[], cases: Case[]) {
  const { results, sql } = await run(changes, cases);
  return { outcomes: cases.map((c, i) => compare(data, c, results[i]!)), sql };
}

/** Which single change, shipped alone, breaks at least one of these cases, and how many. */
export async function attribute(data: Data, run: Runner, changes: string[], failed: Case[]): Promise<Record<string, number>> {
  const found: Record<string, number> = {};
  for (const change of failed.length ? changes : []) {
    const { outcomes } = await replay(data, run, [change], failed);
    const n = outcomes.filter((o) => o.differences.length).length;
    if (n) found[change] = n;
  }
  return found;
}
