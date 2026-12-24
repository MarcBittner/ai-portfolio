import type { Answer, Question } from "./types";

export type Answers = Record<string, Answer>;

/** Records an answer with the evidence it rests on. Answering again adds to the minutes spent. */
export function giveAnswer(answers: Answers, q: Question, choice: string, value?: string): Answers {
  const option = q.options.find((o) => o.id === choice);
  if (!option && !(choice === "own" && q.input && value)) throw new Error(`"${choice}" is not an answer to ${q.key}`);
  const label = option?.label ?? `${q.input!.label}: ${value}`;
  const spent = (answers[q.key]?.spent ?? 0) + q.minutes;
  return { ...answers, [q.key]: { key: q.key, kind: q.kind, who: q.who, choice, value, label, evidence: q.evidence, role: q.role, division: q.divisions[0] ?? "", spent } };
}

export function changed(was: Record<string, string>, now: Record<string, string>): string[] {
  return [...new Set([...Object.keys(was), ...Object.keys(now)])]
    .filter((k) => was[k] !== now[k])
    .map((k) => `${k}: was ${was[k] ?? "nothing"}, now ${now[k] ?? "nothing"}`);
}
