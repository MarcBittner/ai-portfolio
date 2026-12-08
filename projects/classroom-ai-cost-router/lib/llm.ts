export type LlmResult = { ok: true; text: string; tier: string; label: string } | { ok: false; reason: string };

export async function chat(system: string, user: string, maxTokens: number, visitor: string): Promise<LlmResult> {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return { ok: false, reason: "no gateway configured" };
  try {
    for (let attempt = 0; ; attempt++) {
      const r = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({
          messages: [
            { role: "system", content: system },
            { role: "user", content: user },
          ],
          max_tokens: maxTokens,
        }),
        signal: AbortSignal.timeout(30_000),
      });
      if (r.status === 429) {
        const e = (await r.json().catch(() => null))?.error;
        if (e?.retryable && attempt < 1) {
          await new Promise((res) => setTimeout(res, Math.min(Number(e.retry_after) || 10, 15) * 1000));
          continue;
        }
        return { ok: false, reason: "gateway rate limit or queue full" };
      }
      if (!r.ok) return { ok: false, reason: `gateway answered HTTP ${r.status}` };
      const d = await r.json();
      const text = String(d.choices?.[0]?.message?.content ?? "");
      // The gateway's "offline" tier is canned text, not a model answer.
      if (!text || d.x_tier === "offline") return { ok: false, reason: "no model behind the gateway is reachable" };
      return { ok: true, text, tier: String(d.x_tier ?? "unknown"), label: String(d.x_label ?? "") };
    }
  } catch (e) {
    const timedOut = e instanceof Error && e.name === "TimeoutError";
    return { ok: false, reason: timedOut ? "the shared model is busy" : "gateway unreachable" };
  }
}
