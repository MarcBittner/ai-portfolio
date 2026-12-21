import type { ReadinessResult } from "./readiness";

export type Narration = { text: string; source: string; tier: string | null; verified: boolean };

const RULE_ID_RE = /\b[A-Z]{3,6}-\d{2}\b/g;

export function templateNarration(r: ReadinessResult): string {
  const open = [...r.failed, ...r.missing];
  if (!open.length) return `${r.changeId} passes all ${r.counts.pass} checks. Nothing blocks this change.`;
  const list = open.map((x) => `${x.id} (${x.title})`).join("; ");
  if (r.failed.length) {
    return `${r.changeId} is blocked by ${r.failed.length} failing rule${r.failed.length === 1 ? "" : "s"}: ${list}. Fix these before the canary.`;
  }
  return `${r.changeId} needs more evidence before a verdict: ${list}. Record these facts, then re-run the check.`;
}

const SYSTEM_PROMPT =
  "You explain release-readiness rule results to an engineering manager in two short sentences, under 60 words. " +
  "Use only the rule codes and facts given. Mention only the rule codes listed. Do not invent rules or numbers.";

export async function narrateReadiness(result: ReadinessResult, visitor: string, fetchImpl: typeof fetch = fetch): Promise<Narration> {
  const template = templateNarration(result);
  if (!result.failed.length && !result.missing.length) {
    return { text: template, source: "template (nothing to explain)", tier: null, verified: true };
  }
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return { text: template, source: "template (no model configured)", tier: null, verified: true };

  const open = [...result.failed, ...result.missing];
  const allowed = new Set(open.map((r) => r.id));
  const body = {
    max_tokens: 160,
    messages: [
      { role: "system", content: SYSTEM_PROMPT },
      {
        role: "user",
        content: JSON.stringify({
          changeId: result.changeId,
          verdict: result.verdict,
          passingRules: result.counts.pass,
          rulesToExplain: open.map((r) => ({ id: r.id, status: r.status, title: r.title, detail: r.detail })),
        }),
      },
    ],
  };

  try {
    const r = await fetchImpl(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(25_000),
    });
    if (r.status === 429) return { text: template, source: "template (model busy; try again later)", tier: null, verified: false };
    if (!r.ok) return { text: template, source: `template (gateway HTTP ${r.status})`, tier: null, verified: false };
    const j = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const tier = j.x_tier ?? "unknown";
    const text = String(j.choices?.[0]?.message?.content ?? "").trim();
    if (tier === "offline" || !text) return { text: template, source: "template (no model reachable)", tier, verified: false };
    const cited = text.match(RULE_ID_RE) ?? [];
    const bad = cited.filter((id) => !allowed.has(id));
    if (bad.length) {
      return { text: template, source: `template (model reply rejected: cited ${bad.join(", ")}, which did not fail)`, tier, verified: false };
    }
    const label = tier === "fallback" && j.x_label ? `: ${j.x_label}` : "";
    return { text, source: `model via gateway (${tier} tier${label})`, tier, verified: true };
  } catch {
    return { text: template, source: "template (gateway unreachable)", tier: null, verified: false };
  }
}
