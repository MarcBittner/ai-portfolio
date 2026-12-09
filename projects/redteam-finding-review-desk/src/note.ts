// The model only phrases the case for the engineer who owns the code; a draft that adds facts is discarded.
import type { review } from "./review.ts";

type Review = Awaited<ReturnType<typeof review>>;

export function template(r: Review): string {
  if (r.verdict === "false positive") return `I replayed ${r.id} and it does not work. ${r.reason} No change needed from you.`;
  const worst = r.scoreParts[0]!.why;
  return `I reproduced ${r.id} on ${r.route}: ${worst}. ${r.reason} The fix is in the ticket and I am happy to pair on it${r.blocksLaunch ? "; I would not ship without it" : ""}.`;
}

export function ungrounded(draft: string, r: Review): string | null {
  const facts = JSON.stringify(r).replaceAll(",", "");
  for (const n of draft.replaceAll(",", "").match(/\d+(\.\d+)?/g) ?? []) {
    if (!facts.includes(n)) return `it states the number ${n}, which is not in the evidence`;
  }
  if (r.verdict === "confirmed" && /false positive|not exploitable|no action|no change needed/i.test(draft)) return "it argues against a reproduced finding";
  if (r.verdict === "false positive" && /(must|please) fix|is exploitable|critical vulnerability/i.test(draft)) return "it asks for a fix to a finding that did not reproduce";
  return null;
}

export async function note(r: Review, visitor: string) {
  const fallback = (why: string, rejected?: string) => ({ text: template(r), source: "template", why, rejected });
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return fallback("no model is configured");
  const facts = { id: r.id, route: r.route, verdict: r.verdict, severity: r.severity, impact: r.scoreParts.map((p) => p.why), cause: r.reason };
  try {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "You are an application security engineer writing to the engineer who owns this code. Write 2 or 3 plain, friendly, direct sentences saying what happens and why it matters, or why no fix is needed. Use only the facts given. Do not add numbers." },
          { role: "user", content: JSON.stringify(facts) },
        ],
        max_tokens: 120,
      }),
      signal: AbortSignal.timeout(90_000),
    });
    if (!res.ok) return fallback(`the model gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; model?: string };
    const text = d.choices[0]?.message.content.trim() ?? "";
    if (!text || d.x_tier === "offline") return fallback("the gateway had no live model");
    const problem = ungrounded(text, r);
    if (problem) return fallback(`the model draft was rejected: ${problem}`, text);
    return { text, source: `model ${d.model ?? ""} (${d.x_tier ?? "unknown"} tier)`.trim(), why: "checked against the evidence", rejected: undefined };
  } catch {
    return fallback("the model did not answer in time");
  }
}
