import { proveLesson } from "../proof/prove.ts";
import { BadLesson, lessonFromJson } from "../proof/text.ts";
import type { Lesson, Report } from "../proof/types.ts";
import { children } from "../pipeline/stored.ts";
import { type Tokens, promptFor } from "../pipeline/writer.ts";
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

/** Asks the model for one lesson and proves it with the same rules as every other lesson. Nothing is stored. */
export async function writeNew(skill: string, grade: number, theme: string, visitor: string): Promise<Fresh> {
  if (!gateway()) throw new Problem(409, "No model address is set, so no new lesson can be written.");
  const { skills, themes } = choicesForNew();
  if (!skills.some((s) => s.skill === skill && s.grade === grade) || !themes.includes(theme)) throw new Problem(422, "Choose a skill and a theme from the lists.");
  if (busy) throw new Problem(409, "The model is writing a lesson for another visitor. Try again in a moment.");
  busy = true;
  try {
    const prompt = `${promptFor({ kind: "core", core: "new", skill, grade })}\nThe child likes ${theme}: set the stories there.`;
    let res: Response;
    let text: string;
    try {
      res = await fetch(`${gateway()}/v1/chat/completions`, {
        method: "POST", signal: AbortSignal.timeout(60_000),
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "user", content: prompt }], max_tokens: 1500 }),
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
