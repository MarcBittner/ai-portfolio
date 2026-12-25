export type Value = string | number | boolean | null;
export type When = [string, "is" | "from" | "below", string | number];
export type Rule = { target: string; when: When[]; effect: "set" | "times" | "plus"; value: string | number };
export type Gap = { column: string; kept: Value; app: Value };
export type Suggestion = { rule: Rule; words: string; at: number; fixes: number[]; breaks: number[]; against: number[];
  gap: { column: string; under: number; over: number } | null; twins: { rule: Rule; words: string }[] };
export type Study = {
  sheet: string; sheets: string[]; head: number; total: number; typed: number; proof: number; unread: Record<string, string>;
  columns: { title: string; letter: string; formula: string | null }[];
  rows: { row: number; cells: Value[] }[];
  overrides: { row: number; column: string; formula: Value }[];
  before: number; right: number; wrong: { row: number; gaps: Gap[] }[]; both: number[]; off: Record<string, number>;
  rules: (Rule & { words: string; used: number })[]; suggestions: Suggestion[]; questions: Question[]; model: boolean;
};
export type Answer = { label: string; rule: Rule; words: string };
export type Question = { words: string; target: string; first: string; answers: Answer[] };
export type Field = { column: string; number: boolean; last: string | number; choices: string[] };
export type Tried = { values: { column: string; value: Value }[];
  steps: { column: string; formula: Value; value: Value; words: string; others: string[]; seen: number; answers: Answer[] }[] };
export type Ideas = { by: string | null; note: string; kept: Suggestion[]; refused: string[] };
export type Work = { file: string | null; name: string; sheet: string | null; rules: Rule[]; decided: Record<string, string>; refused: string[] };

export async function post<T>(path: string, work: Work, more: object = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ file: work.file, sheet: work.sheet, rules: work.rules.map(bare), ...more }) });
  } catch {
    throw new Error("The server did not answer. Your work is still on this page; try again.");
  }
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof body?.detail === "string" ? body.detail : `The server answered with an error (${r.status}).`);
  return body;
}

export const bare = ({ target, when, effect, value }: Rule): Rule => ({ target, when, effect, value });
