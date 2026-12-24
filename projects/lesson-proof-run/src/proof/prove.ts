import { Refused } from "./fraction.ts";
import { type Rules, checkAnswer, checkCalculation, checkChoices, checkLine, checkQuestion, checkSay, checkStep, checkTheme, oddWords, rulesFor } from "./lines.ts";
import type { Lesson, Line, LineCheck, Practice, Report, Verdict } from "./types.ts";

/** Goes up when a rule changes, so a stored proof says which rules it was made with. */
export const ENGINE = "rules-2";

/** The lines of a lesson in reading order. The id names the place: "p1.choice.3". */
export function linesOf(lesson: Lesson): { id: string; label: string; text: string }[] {
  const out: { id: string; label: string; text: string }[] = [];
  for (const b of lesson.blocks) {
    if (b.say) out.push({ id: `${b.id}.say`, label: "voice", text: b.say });
    if (b.show) out.push({ id: `${b.id}.show`, label: "screen", text: b.show });
  }
  for (const p of lesson.practice) {
    if (p.question) out.push({ id: `${p.id}.question`, label: "question", text: p.question });
    p.choices.forEach((c, i) => out.push({ id: `${p.id}.choice.${i + 1}`, label: `choice ${i + 1}`, text: c }));
    if (p.answer) out.push({ id: `${p.id}.answer`, label: "answer", text: p.answer });
    if (p.calculation) out.push({ id: `${p.id}.calculation`, label: "calculation", text: p.calculation });
    if (p.hint) out.push({ id: `${p.id}.hint`, label: "hint", text: p.hint });
    p.steps.forEach((s, i) => out.push({ id: `${p.id}.step.${i + 1}`, label: `step ${i + 1}`, text: s }));
  }
  return out;
}

/** Returns a copy of the lesson with some lines replaced. Unknown ids are ignored. */
export function withLines(lesson: Lesson, texts: Record<string, string>): Lesson {
  const get = (id: string, old: string) => (typeof texts[id] === "string" && Object.hasOwn(texts, id) ? texts[id]! : old);
  return {
    ...lesson,
    blocks: lesson.blocks.map((b) => ({ ...b, say: get(`${b.id}.say`, b.say), show: get(`${b.id}.show`, b.show) })),
    practice: lesson.practice.map((p) => ({
      ...p,
      question: get(`${p.id}.question`, p.question),
      choices: p.choices.map((c, i) => get(`${p.id}.choice.${i + 1}`, c)),
      answer: get(`${p.id}.answer`, p.answer),
      calculation: get(`${p.id}.calculation`, p.calculation),
      hint: get(`${p.id}.hint`, p.hint),
      steps: p.steps.map((s, i) => get(`${p.id}.step.${i + 1}`, s)),
    })),
  };
}

function checkPractice(p: Practice, rules: Rules, put: (id: string, c: LineCheck) => void) {
  put(`${p.id}.question`, checkQuestion(p.question, p.calculation, rules));
  checkChoices(p.choices, p.answer, rules).forEach((c, i) => put(`${p.id}.choice.${i + 1}`, c));
  put(`${p.id}.answer`, checkAnswer(p.answer, p.calculation, rules));
  put(`${p.id}.calculation`, checkCalculation(p.calculation, rules));
  put(`${p.id}.hint`, checkStep(p.hint, p, rules));
  p.steps.forEach((s, i) => put(`${p.id}.step.${i + 1}`, checkStep(s, p, rules, p.steps.slice(0, i), i === p.steps.length - 1)));
}

/** Proves the whole lesson. With a core, every line must also keep the numbers of the core. */
export function proveLesson(lesson: Lesson, core?: Lesson): Report {
  const rules = rulesFor(lesson.grade, lesson.limits);
  const checks = new Map<string, LineCheck>();
  for (const b of lesson.blocks) {
    if (b.say) checks.set(`${b.id}.say`, checkSay(b.say, b.show, rules));
    if (b.show) checks.set(`${b.id}.show`, checkLine(b.show, rules));
  }
  for (const p of lesson.practice) checkPractice(p, rules, (id, c) => checks.set(id, c));

  const before = core ? new Map(linesOf(core).map((l) => [l.id, l.text])) : null;
  const lines: Line[] = linesOf(lesson).map((l) => {
    let c = checks.get(l.id)!;
    if (before) c = againstCore(before.get(l.id), l.text, c);
    return { ...l, ...c };
  });
  const counts: Report["counts"] = { right: 0, wrong: 0, not_checked: 0, words: 0, total: lines.length };
  for (const l of lines) counts[l.verdict as Verdict]++;
  const nothing = counts.right === 0;
  return { engine: ENGINE, verdict: counts.wrong ? "failed" : counts.not_checked || nothing ? "needs_person" : "passed", counts, lines };
}

function againstCore(core: string | undefined, text: string, c: LineCheck): LineCheck {
  if (core === text) return c;
  if (core === undefined) return { verdict: "wrong", kind: "theme", reason: "The theme rewrite added a line." };
  try {
    if (c.verdict === "not_checked" && oddWords(text).length > oddWords(core).length) return c;
    const t = checkTheme(core, text);
    if (!t) return c;
    if (c.verdict === "wrong") return { ...c, reason: `${c.reason} ${t}` };
    return { verdict: "wrong", kind: "theme", reason: t };
  } catch (e) {
    if (e instanceof Refused) return c;
    throw e;
  }
}
