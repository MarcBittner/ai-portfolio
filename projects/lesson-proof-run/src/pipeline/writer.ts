import { countTokens } from "gpt-tokenizer/encoding/o200k_base";
import type { Lesson } from "../proof/types.ts";
import type { Texts } from "./stored.ts";

export type WriterRequest =
  | { kind: "core"; core: string; skill: string; grade: number }
  | { kind: "theme"; child: number; id: string; theme: string; lines: Texts }
  | { kind: "repair"; subject: string; try: number; lines: { id: string; text: string; reason: string }[]; context: string };
export type Tokens = { in: number; out: number };
export type Reply = { data: unknown; tokens: Tokens };
export type Writer = (r: WriterRequest) => Promise<Reply>;

/** The writer said no, or did not answer. The step is tried again later. */
export class WriterRefused extends Error {}

const SHAPE = `{"grade": 4, "skill": "...", "blocks": [{"say": "...", "show": "6 × 8 = 48"}], "practice": [{"question": "...", "choices": ["..."], "answer": "...", "calculation": "6 × 8", "hint": "...", "steps": ["..."]}]}`;

/** The text a model would be sent. Children are numbers; there is no name to leave out. */
export function promptFor(r: WriterRequest): string {
  switch (r.kind) {
    case "core":
      return `Write one maths lesson for grade ${r.grade}, skill: ${r.skill}. Use plain words and no theme.\nThree blocks: "say" is the spoken script with every number in words, "show" is the one equation on the screen at that moment.\nTwo practice questions: exactly one choice equals the answer. "calculation" is the sum that gives the answer. Each worked step is one true equation; never chain a second sum behind a result.\nAnswer with JSON only, in this shape:\n${SHAPE}`;
    case "theme":
      return `Rewrite these lines of a maths lesson for a child who likes ${r.theme}. Change the things in the story. Keep every number and every unit exactly as it is.\nAnswer with JSON only: {"lines": {"<line id>": "<new text>"}}\n${JSON.stringify(r.lines)}`;
    case "repair":
      return `A check found these lines of a maths lesson wrong. Write only these lines again.\n${r.lines.map((l) => `${l.id}: ${l.text}\n  wrong because: ${l.reason}`).join("\n")}\nThe whole lesson, for context:\n${r.context}\nAnswer with JSON only: {"lines": {"<line id>": "<new text>"}}`;
  }
}

export const tokensOf = (r: WriterRequest, answer: string): Tokens => ({ in: countTokens(promptFor(r)), out: countTokens(answer) });

/** Asks the writer over HTTP. The demo's writer is the /api/writer route, which answers from the stored files. */
export function httpWriter(url: string, timeoutMs = 15_000): Writer {
  return async (r) => {
    let res: Response;
    try {
      res = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(r), signal: AbortSignal.timeout(timeoutMs) });
    } catch {
      throw new WriterRefused("no answer");
    }
    const text = await res.text();
    if (!res.ok) throw new WriterRefused(`answered ${res.status}`);
    return { data: JSON.parse(text), tokens: tokensOf(r, text) };
  };
}

export function textsFrom(data: unknown): Texts {
  const lines = (data as { lines?: unknown } | null)?.lines;
  if (typeof lines !== "object" || lines === null || Array.isArray(lines)) throw new Error("the writer's answer has no lines");
  return Object.fromEntries(Object.entries(lines).filter((e): e is [string, string] => typeof e[1] === "string"));
}

export type StoredAnswer = Lesson | { lines: Texts };
