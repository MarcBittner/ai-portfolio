import { BadAnswer, checkAnswer, PROMPT, readByRule } from "./reading.js";
import type { Changes } from "./types.js";

export interface Reading {
  changes: Changes;
  by: "model" | "rule";
  why: string;
}

/** A visitor waits this long at most before the rules take over. */
const TIMEOUT = 8_000;

async function ask(url: string, request: string): Promise<string> {
  const key = process.env.LLM_API_KEY;
  const r = await fetch(`${url.replace(/\/+$/, "").replace(/\/v1$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", ...(key ? { authorization: `Bearer ${key}` } : {}) },
    body: JSON.stringify({ model: process.env.LLM_MODEL ?? "default", temperature: 0, max_tokens: 500, messages: [{ role: "system", content: PROMPT }, { role: "user", content: request }] }),
    signal: AbortSignal.timeout(TIMEOUT),
  });
  if (!r.ok) throw new Error(String(r.status));
  const body = (await r.json()) as { choices?: { message?: { content?: string } }[] };
  return body.choices?.[0]?.message?.content ?? "";
}

/** Reads the request once, before the rehearsal. The model's answer counts only when the check lets it through. */
export async function readRequest(request: string): Promise<Reading> {
  const url = process.env.LLM_GATEWAY_URL;
  if (!url) return { changes: readByRule(request), by: "rule", why: "No model is connected." };
  try {
    return { changes: checkAnswer(await ask(url, request), request), by: "model", why: "Each value was found word for word in the message." };
  } catch (e) {
    return { changes: readByRule(request), by: "rule", why: e instanceof BadAnswer ? `The model's answer was refused: ${e.message}.` : "The model did not answer." };
  }
}
