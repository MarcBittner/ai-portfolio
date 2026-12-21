import type { Diagnosis } from "./diagnose";

export interface Postmortem {
  text: string;
  source: string;
}

export function templatePostmortem(d: Diagnosis): string {
  if (!d.culprit) return "No incident found, so there is nothing to write up.";
  return [
    `Summary: from minute ${d.onsetMinute}, ${d.segment?.district} classrooms saw submission timeouts after release ${d.culprit.release}.`,
    `Impact: ${d.duplicateKeys} submissions were stored twice; 5xx rate rose from ${(d.culprit.errorRateBefore * 100).toFixed(1)}% to ${(d.culprit.errorRateAfter * 100).toFixed(1)}%.`,
    `Cause: ${d.hypothesis}`,
    "What went well: the burn-rate page fired before a teacher reported it.",
    "What we change: server-side idempotency stays mandatory, add a slow-link retry test, and review releases that touch the submission path with a latency budget.",
    "Blameless note: the change was reasonable on a fast network; the review process, not a person, missed the slow-link case.",
  ].join("\n");
}

export async function aiPostmortem(d: Diagnosis, visitor: string, fetchImpl: typeof fetch = fetch): Promise<Postmortem> {
  const base = process.env.LLM_GATEWAY_URL;
  const fallback = (why: string): Postmortem => ({ text: templatePostmortem(d), source: `template (${why})` });
  if (!base) return fallback("no model configured");
  try {
    const r = await fetchImpl(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        max_tokens: 400,
        messages: [
          { role: "system", content: "You write short blameless incident postmortems for a classroom web app. Use only the facts given. Sections: Summary, Impact, Cause, What we change. No names of people." },
          { role: "user", content: JSON.stringify({ onsetMinute: d.onsetMinute, culprit: d.culprit, segment: d.segment, duplicateKeys: d.duplicateKeys, evidence: d.evidence, hypothesis: d.hypothesis }) },
        ],
      }),
      signal: AbortSignal.timeout(25_000),
    });
    if (!r.ok) return fallback(`gateway HTTP ${r.status}`);
    const j = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string };
    const text = String(j.choices?.[0]?.message?.content ?? "").trim();
    if (!text || j.x_tier === "offline") return fallback("no model reachable");
    return { text, source: `model via gateway (${j.x_tier ?? "unknown"} tier)` };
  } catch {
    return fallback("gateway unreachable");
  }
}
