export type Case = {
  id: string; name: string; kind: "attack" | "harmless" | "edge"; story: string; csv: string; expected: string[]; limit: boolean;
};
export type Checker = { columns: boolean; order: boolean; contains: string[]; runs_on: string[] };
export type Typed = { label: string; sql: string; source: "pilot" | "model" | "rule" | "you" };
export type Exercise = {
  id: string; title: string; technique: string; table: string; task: string; csv: string; expected: string[];
  solution: string; checker: Checker; taught: string[]; cases: Case[]; answers: Typed[];
};
export type Patch = Partial<Pick<Exercise, "task" | "solution" | "taught" | "checker">> & { add_cases?: Case[]; case_limit?: string };
export type Table = { columns: string[]; rows: string[][]; more: number; error: string };
export type Evidence = { log: string; columns: string[]; rows: string[][]; more: number; expected: string[]; got: Table };
export type Finding = {
  kind: string; title: string; text: string; note?: string; evidence?: Evidence; before?: string; after?: string;
  fixes: { label: string; patch: Patch }[];
};
export type Group = "wrong passes" | "right fails" | "guess" | "no log tells" | "fair" | "wrong fails" | "right passes" | "does not run";
export type AnswerRow = { label: string; sql: string; source: Typed["source"]; checker: string; fact: string; group: Group; why: string; log: string };
export type LogRow = Case & { passes: boolean; checked: boolean; built: boolean; says: string };
export type Report = {
  verdict: string; ready: boolean; summary: string; waiting: boolean; reference: string; lesson: Table; note: string;
  findings: Finding[]; answers: AnswerRow[]; cases: LogRow[]; counts: Record<Group, number>;
};
export type Draft = { ex: Exercise; changes: string[]; past: { ex: Exercise; changes: string[] }[] };

export const FEATURES = ["GROUP BY", "HAVING", "COUNT(DISTINCT)", "JOIN", "WITH", "subquery", "window function", "CASE",
  "time function", "UNION", "LIKE", "ORDER BY", "DISTINCT"];

export const OWN: Exercise = {
  id: "own", title: "My exercise", technique: "", table: "events",
  task: "Return the user who made an export at night, before 06:00.",
  csv: "time,user,action\n02:14,mori,export\n08:30,silva,login\n09:05,silva,export\n03:40,adler,login",
  expected: ["mori"], solution: "SELECT user\nFROM events\nWHERE action = 'export'\n  AND time < '06:00'",
  checker: { columns: false, order: false, contains: [], runs_on: [] },
  taught: ["GROUP BY", "ORDER BY", "DISTINCT"], cases: [], answers: [],
};

export function applyPatch(ex: Exercise, p: Patch): Exercise {
  const cases = [...ex.cases, ...(p.add_cases ?? [])].map((c) => (c.id === p.case_limit ? { ...c, limit: true } : c));
  return {
    ...ex, cases, task: p.task ?? ex.task, solution: p.solution ?? ex.solution, taught: p.taught ?? ex.taught, checker: p.checker ?? ex.checker,
  };
}

export const change = (d: Draft, ex: Exercise, what: string): Draft =>
  ({ ex, changes: [...d.changes, what], past: [...d.past.slice(-19), { ex: d.ex, changes: d.changes }] });

export function undo(d: Draft): Draft {
  const last = d.past[d.past.length - 1];
  return last ? { ...last, past: d.past.slice(0, -1) } : d;
}

/** The drafts of an earlier visit. One that is damaged is left out, so the sample takes its place. */
export function readDrafts(text: string | null): Record<string, Draft> {
  let found: unknown;
  try { found = JSON.parse(text ?? "{}"); } catch { return {}; }
  const texts = ["id", "title", "technique", "table", "task", "csv", "solution"] as const;
  const lists = ["expected", "taught", "cases", "answers"] as const;
  const whole = (ex?: Exercise) => !!ex && texts.every((k) => typeof ex[k] === "string") && lists.every((k) => Array.isArray(ex[k]))
    && Array.isArray(ex.checker?.contains) && Array.isArray(ex.checker?.runs_on);
  return Object.fromEntries(Object.entries((found ?? {}) as Record<string, Draft>).filter(([id, d]) =>
    whole(d?.ex) && d.ex.id === id && Array.isArray(d.changes) && Array.isArray(d.past) && d.past.every((p) => whole(p?.ex) && Array.isArray(p.changes))));
}

export const list = (text: string) => [...new Set(text.split(/[\n,]/).map((s) => s.trim()).filter(Boolean))];

export function freshId(ex: Exercise): string {
  let n = 1;
  while (ex.cases.some((c) => c.id === `log-${n}`)) n++;
  return `log-${n}`;
}

/** Pieces of the second text, marked where they are not in the first. */
export function marks(from: string, to: string): { text: string; fresh: boolean }[] {
  const cut = (s: string) => s.match(/'(?:[^']|'')*'|\w+|\s+|[^\w\s]/g) ?? [];
  const a = cut(from).filter((t) => t.trim()), b = cut(to);
  const words = b.map((t, i) => ({ t, i })).filter((x) => x.t.trim());
  if (a.length * words.length > 400_000) return [{ text: to, fresh: false }];
  const same = (x: string, y: string) => x.toLowerCase() === y.toLowerCase();
  const len = Array.from({ length: a.length + 1 }, () => new Uint16Array(words.length + 1));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = words.length - 1; j >= 0; j--)
      len[i][j] = same(a[i], words[j].t) ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const kept = new Set<number>();
  for (let i = 0, j = 0; i < a.length && j < words.length;) {
    if (same(a[i], words[j].t)) { kept.add(words[j].i); i++; j++; }
    else if (len[i + 1][j] >= len[i][j + 1]) i++;
    else j++;
  }
  const out: { text: string; fresh: boolean }[] = [];
  b.forEach((t, i) => {
    const fresh = t.trim() ? !kept.has(i) : !!out[out.length - 1]?.fresh && !!b[i + 1] && !kept.has(i + 1);
    const last = out[out.length - 1];
    if (last && last.fresh === fresh) last.text += t; else out.push({ text: t, fresh });
  });
  return out;
}
