import { proveLesson } from "../proof/prove.ts";
import { BadLesson, lessonFromJson } from "../proof/text.ts";
import type { Lesson, Report } from "../proof/types.ts";
import { children } from "../pipeline/stored.ts";
import type { Tokens } from "../pipeline/writer.ts";
import { countTokens } from "gpt-tokenizer/encoding/o200k_base";
import { Problem } from "./http.ts";

export const gateway = () => (process.env.LLM_GATEWAY_URL ?? "").replace(/\/+$/, "");
export type Fresh = { lesson: Lesson; report: Report; label: string; tokens: Tokens };

export const choicesForNew = () => {
  const all = children();
  const skills = [...new Map(all.map((c) => [`${c.skill}|${c.grade}`, { skill: c.skill, grade: c.grade }])).values()].sort((a, b) => a.grade - b.grade || a.skill.localeCompare(b.skill));
  return { skills, themes: [...new Set(all.map((c) => c.theme))].sort() };
};

let busy = false;

/** The shared gateway gives at most 1024 tokens per answer, so a new lesson is shorter than a stored one. */
const MAX_TOKENS = 700;
const WAIT_MS = 90_000;
const newLessonPrompt = (skill: string, grade: number, theme: string) => `Write one short maths lesson for grade ${grade}, skill: ${skill}. The child likes ${theme}: set the stories there.
"blocks" has two entries. "say" is one or two spoken sentences with every number in words. "show" is the one equation on the screen at that moment.
"practice" has one entry: a question, three choices of which exactly one equals the answer, "calculation" with the sum that gives the answer, a hint, and steps that are one true equation each.
Answer with JSON only, in this shape:
{"blocks": [{"say": "...", "show": "..."}, {"say": "...", "show": "..."}], "practice": [{"question": "...", "choices": ["...", "...", "..."], "answer": "...", "calculation": "...", "hint": "...", "steps": ["..."]}]}`;

/** Asks the model for one lesson and proves it with the same rules as every other lesson. Nothing is stored. */
export async function writeNew(skill: string, grade: number, theme: string, visitor: string): Promise<Fresh> {
  if (!gateway()) throw new Problem(409, "No model address is set, so no new lesson can be written.");
  const { skills, themes } = choicesForNew();
  if (!skills.some((s) => s.skill === skill && s.grade === grade) || !themes.includes(theme)) throw new Problem(422, "Choose a skill and a theme from the lists.");
  if (busy) throw new Problem(409, "The model is writing a lesson for another visitor. Try again in a moment.");
  busy = true;
  try {
    const prompt = newLessonPrompt(skill, grade, theme);
    let res: Response;
    let text: string;
    try {
      res = await fetch(`${gateway()}/v1/chat/completions`, {
        method: "POST", signal: AbortSignal.timeout(WAIT_MS),
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "user", content: prompt }], max_tokens: MAX_TOKENS }),
      });
      text = await res.text();
    } catch {
      throw new Problem(424, "The model did not answer in time. The stored drafts still work.");
    }
    if (!res.ok) throw new Problem(res.status === 429 ? 409 : 424, res.status === 429 ? "The model's allowance is used up for now. Try again later." : `The model answered with an error (${res.status}).`);
    let content = "";
    let label = "";
    try {
      const d = JSON.parse(text);
      content = String(d.choices[0].message.content);
      label = String(d.x_label ?? d.model ?? "");
    } catch {
      throw new Problem(424, "The model's answer could not be read.");
    }
    const json = content.slice(content.indexOf("{"), content.lastIndexOf("}") + 1);
    try {
      const lesson: Lesson = { ...lessonFromJson(JSON.parse(json)), id: "new", grade, skill, theme };
      return { lesson, report: proveLesson(lesson), label, tokens: { in: countTokens(prompt), out: countTokens(content) } };
    } catch (e) {
      if (e instanceof BadLesson || e instanceof SyntaxError) throw new Problem(422, "The model did not write a lesson in the asked shape. Such an answer is thrown away. Try again.");
      throw e;
    }
  } finally {
    busy = false;
  }
}
