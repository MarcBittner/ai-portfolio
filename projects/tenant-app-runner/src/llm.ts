import { clamp, KEYS, LABELS, ruleLimits, tighten, type Limits, type Risk } from "./limits.js";

const SYSTEM =
  "You set resource limits for one app on a shared server. Answer with one JSON object and nothing else. " +
  "Keys: memoryMb (a number from 32 to 128), timeoutMs (a number from 50 to 1000), concurrency (a number from 1 to 8), " +
  "rps (a number from 5 to 100, and not below the app's normal traffic unless heavy traffic is the danger), why (one short sentence about the danger in this code).";

export interface Sizing {
  limits: Limits;
  by: "model+rules" | "rules";
  why: string;
  modelAsked?: Partial<Limits>;
  label: string;
  /** what the model changed, in words for the page */
  notes: string[];
}

function modelLabel(d: any) {
  const small = d.x_tier === "fallback";
  const name = small ? (/qwen2\.5-3b/i.test(`${d.model} ${d.x_label}`) ? "Qwen 2.5 3B" : "") : (d.model ?? "");
  return `Suggested by a ${small ? "small " : ""}language model${name ? ` (${name})` : ""}. It can only make the rule limits stricter.`;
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

export async function size(code: string, risk: Risk, hint: string, visitor: string, useModel: boolean, traffic: number): Promise<Sizing> {
  const rules = ruleLimits(risk);
  const fallback = (label: string): Sizing => ({ limits: rules, by: "rules", why: "", label, notes: [] });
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
          { role: "user", content: `Known problem: ${hint || "none found"}.\nNormal traffic: ${traffic} requests per second.\nCode:\n${code}` },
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
    const wanted = clamp(asked, rules).limits;
    const limits = tighten(rules, wanted, risk === "traffic" ? 0 : traffic);
    const stricter = KEYS.filter((k) => limits[k] < rules[k]).map((k) => `${LABELS[k]} from ${rules[k]} to ${limits[k]}`);
    const notes = [stricter.length ? `The model made this stricter: ${stricter.join(", ")}.` : "The model kept the rule limits."];
    if (wanted.rps < limits.rps)
      notes.push(`It asked for ${Number(asked.rps)} requests per second, but this app normally receives ${traffic}, so ${limits.rps} was kept.`);
    return {
      limits,
      notes,
      by: "model+rules",
      why: String(asked.why ?? "").slice(0, 240),
      modelAsked: {
        memoryMb: Number(asked.memoryMb), timeoutMs: Number(asked.timeoutMs),
        concurrency: Number(asked.concurrency), rps: Number(asked.rps),
      },
      label: modelLabel(d),
    };
  } catch {
    return fallback("Sized by rules only (model did not answer in time).");
  }
}
