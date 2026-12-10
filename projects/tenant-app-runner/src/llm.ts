import { clamp, ruleLimits, tighten, type Limits, type Risk } from "./limits.js";

const SYSTEM =
  "You set resource limits for one app on a shared server. Answer with one JSON object and nothing else. " +
  "Keys: memoryMb (a number from 32 to 128), timeoutMs (a number from 50 to 1000), concurrency (a number from 1 to 8), " +
  "rps (a number from 5 to 100), why (one short sentence about the danger in this code).";

export interface Sizing {
  limits: Limits;
  by: "model+rules" | "rules";
  why: string;
  modelAsked?: Partial<Limits>;
  label: string;
}

export function parseModel(text: string): Record<string, unknown> | null {
  const json = /\{[\s\S]*\}/.exec(text)?.[0];
  if (!json) return null;
  try {
    const o = JSON.parse(json) as Record<string, unknown>;
    return ["memoryMb", "timeoutMs", "concurrency", "rps"].every((k) => Number.isFinite(Number(o[k]))) ? o : null;
  } catch {
    return null;
  }
}

export async function size(code: string, risk: Risk, hint: string, visitor: string, useModel: boolean): Promise<Sizing> {
  const rules = ruleLimits(risk);
  const fallback = (label: string): Sizing => ({ limits: rules, by: "rules", why: "", label });
  const url = process.env.LLM_GATEWAY_URL;
  if (!useModel) return fallback("Sized by rules only (model switched off).");
  if (!url) return fallback("Sized by rules only (no model configured).");
  try {
    const ask = () => fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [
          { role: "system", content: SYSTEM },
          { role: "user", content: `Known problem: ${hint || "none found"}.\nCode:\n${code}` },
        ],
        max_tokens: 120,
      }),
      signal: AbortSignal.timeout(45_000),
    });
    let res = await ask();
    if (res.status === 429 && ((await res.clone().json().catch(() => ({}))) as any).retryable) {
      await new Promise((r) => setTimeout(r, 10_000));
      res = await ask();
    }
    if (!res.ok) return fallback(`Sized by rules only (model gateway answered ${res.status}).`);
    const d = (await res.json()) as any;
    if (d.x_tier === "offline") return fallback("Sized by rules only (no model available right now).");
    const asked = parseModel(String(d.choices?.[0]?.message?.content ?? ""));
    if (!asked) return fallback("Sized by rules only (the model's reply was not usable JSON).");
    return {
      limits: tighten(rules, clamp(asked, rules).limits),
      by: "model+rules",
      why: String(asked.why ?? "").slice(0, 240),
      modelAsked: {
        memoryMb: Number(asked.memoryMb), timeoutMs: Number(asked.timeoutMs),
        concurrency: Number(asked.concurrency), rps: Number(asked.rps),
      },
      label: d.x_tier === "fallback" ? String(d.x_label || "Answered by a small fallback model.") : `Model: ${d.model ?? d.x_tier}`,
    };
  } catch {
    return fallback("Sized by rules only (model did not answer in time).");
  }
}
