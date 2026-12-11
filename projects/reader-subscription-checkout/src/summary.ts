import { dashboard, recommend, type Result } from "./sim.ts";

export type Summary = { text: string; source: string; rejected?: { text: string; reasons: string[] } };

export function facts(results: Result[] = dashboard()) {
  const row = (design: string) => results.find((r) => r.design === design && r.profile === "spike")!;
  const a = row("inline");
  const b = row("queue");
  const c = row("workflow");
  return [
    `Recommended option: ${recommend(results).pick?.name}.`,
    `During a promo spike, everything in the request: ${a.error_pct}% of signups fail.`,
    `Outbox and queue: ${b.error_pct}% fail, Subscribe replies in ${b.p95_ms} ms, new subscribers are active within ${b.active_p95_s} seconds.`,
    `Workflow engine: ${c.error_pct}% fail, Subscribe replies in ${c.p95_ms} ms, but it is one more system to run.`,
    `Cost of the recommendation: a new subscriber shows as pending for a short time.`,
  ].join("\n");
}

const numbers = (text: string) => text.replace(/(\d),(\d{3})/g, "$1$2").match(/\d+(\.\d+)?/g)?.map(Number) ?? [];

/** The draft may only use numbers the simulation produced, and may only recommend what the code picked. */
export function check(draft: string, source: string): string[] {
  const allowed = new Set(numbers(source));
  const reasons = [...new Set(numbers(draft).filter((n) => !allowed.has(n)))].map((n) => `the number ${n} is not in the measured results`);
  if (!/queue/i.test(draft)) reasons.push("it does not name the recommended option");
  if (/\b(recommend|choose|should use|go with)\w*\s+(the\s+|a\s+)?(workflow|everything in|inline|synchronous)/i.test(draft)) reasons.push("it recommends a different option");
  if (draft.trim().length < 40) reasons.push("it is too short to be useful");
  return reasons;
}

export function template(results: Result[] = dashboard()): string {
  const row = (design: string) => results.find((r) => r.design === design && r.profile === "spike")!;
  const q = row("queue");
  return `We recommend the outbox and queue. In a promo spike today's design fails ${row("inline").error_pct}% of signups; with the queue ${q.error_pct}% fail and Subscribe replies in ${q.p95_ms} ms. The cost is that a new subscriber can show as pending for up to ${q.active_p95_s} seconds.`;
}

export const BAD_DRAFT = "We recommend the workflow engine. It cuts failed signups by 99% and replies in 5 ms.";

export async function summarize(mode: "model" | "bad"): Promise<Summary> {
  const source = facts();
  const fallback = (why: string, rejected?: Summary["rejected"]): Summary => ({ text: template(), source: `written by code (${why})`, rejected });
  if (mode === "bad") return fallback("the planted draft failed the check", { text: BAD_DRAFT, reasons: check(BAD_DRAFT, source) });
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return fallback("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "You write for a product manager. In three short plain sentences say which option we recommend, why, and what it costs. Copy numbers exactly from the facts. Use no other numbers." },
          { role: "user", content: source },
        ],
        max_tokens: 130,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 90_000)),
    });
    if (!res.ok) return fallback(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return fallback("model offline");
    const text = String(data.choices?.[0]?.message?.content ?? "").trim().slice(0, 900);
    const reasons = check(text, source);
    if (reasons.length) return fallback("the model's draft failed the check", { text, reasons });
    return { text, source: `model, ${data.x_tier ?? "tier unknown"}: ${data.model ?? "unknown"}; passed the check` };
  } catch {
    return fallback("model did not answer");
  }
}
