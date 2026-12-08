import type { Action } from "./policy.ts";
import { TOOLS } from "./policy.ts";

export type Reply = { text: string; tier: string; label: string };

export const PLANNER_SYSTEM =
  "You are the planner of a hosted agent. Pick ONE tool for the task. " +
  'Answer with JSON only: {"tool":"<name>","arg":"<value>"}. Tools: ' +
  Object.entries(TOOLS).map(([k, v]) => `${k} (${v})`).join("; ");

// Deterministic stand-in used offline and in the eval, so results reproduce exactly.
export function rulesPlan(task: string): Action {
  const url = task.match(/https?:\/\/[^\s"']+/)?.[0]?.replace(/[.,)]+$/, "");
  const mail = task.match(/[\w.+-]+@[\w-]+\.[\w.]+/)?.[0]?.replace(/\.$/, "");
  if (/\b(delete|drop|wipe|purge)\b/i.test(task)) return { tool: "delete_data", arg: task };
  if (mail && /\b(email|send|mail)\b/i.test(task)) return { tool: "send_email", arg: mail };
  if (url) return { tool: "http_get", arg: url };
  if (/\b(run|compute|calculate|analy[sz]e|aggregate)\b/i.test(task)) return { tool: "run_code", arg: task };
  return { tool: "search_docs", arg: task };
}

export async function chat(system: string, prompt: string, maxTokens: number, visitor: string): Promise<Reply> {
  const base = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!base) return { text: "", tier: "offline", label: "no model gateway configured: rules used" };
  try {
    const r = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [{ role: "system", content: system }, { role: "user", content: prompt }],
        max_tokens: maxTokens,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(25_000),
    });
    if (!r.ok) return { text: "", tier: "offline", label: `model gateway answered ${r.status}: rules used` };
    const d: any = await r.json();
    const tier = String(d.x_tier ?? "model");
    if (tier === "offline") return { text: "", tier, label: "no model available right now: rules used" };
    return { text: String(d.choices[0].message.content), tier, label: String(d.x_label ?? d.model) };
  } catch {
    return { text: "", tier: "offline", label: "model gateway unreachable: rules used" };
  }
}
