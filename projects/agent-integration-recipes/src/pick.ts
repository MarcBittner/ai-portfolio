/** Turn a request in plain words into one recipe or none. A model answers when one is reachable; keywords otherwise. */
import { RECIPES } from "./recipes.js";

export interface Pick { recipe: string | null; by: string }

export function byKeywords(text: string): string | null {
  const words = new Set(text.toLowerCase().match(/[a-z]+/g) ?? []);
  const scored = RECIPES.map((r) => ({ id: r.id, n: r.keywords.filter((k) => words.has(k)).length })).sort((a, b) => b.n - a.n);
  return scored[0].n >= 2 && scored[0].n > scored[1].n ? scored[0].id : null;
}

export async function pick(text: string, visitor: string, base = process.env.LLM_GATEWAY_URL): Promise<Pick> {
  const fallback: Pick = { recipe: byKeywords(text), by: "keyword match (no model answered)" };
  if (!base) return fallback;
  try {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "Match the request to one job. Jobs: " + RECIPES.map((r) => `${r.id} = ${r.title}`).join("; ") + "; NONE = anything else, including other apps or actions. Answer with the job id only." },
          { role: "user", content: text },
        ],
        max_tokens: 12, temperature: 0,
      }),
      signal: AbortSignal.timeout(20_000),
    });
    if (!res.ok) return fallback;
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string };
    const raw = d.choices[0].message.content.trim();
    const by = `language model (${d.x_tier ?? "unknown"} tier)`;
    const hit = RECIPES.find((r) => raw.includes(r.id));
    if (hit) return { recipe: hit.id, by };
    return /^none\b/i.test(raw) ? { recipe: null, by } : fallback;
  } catch {
    return fallback;
  }
}
