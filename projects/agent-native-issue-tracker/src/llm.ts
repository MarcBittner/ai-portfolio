export interface ModelAnswer { text: string; tier: string; label: string }
export type Ask = (system: string, user: string, maxTokens: number) => Promise<ModelAnswer>;

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, user, maxTokens) => {
    let res: Response | undefined;
    for (let attempt = 0; attempt < 8; attempt++) {
      try {
        res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
          method: "POST",
          headers: { "content-type": "application/json", "x-visitor-id": visitor },
          body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens, temperature: 0 }),
          signal: AbortSignal.timeout(70_000),
        });
      } catch (e) {
        if (attempt < 2) { await new Promise((r) => setTimeout(r, 1500)); continue; }
        throw new Error("could not reach the model gateway");
      }
      if (res.status >= 500 && attempt < 2) { await new Promise((r) => setTimeout(r, 1500)); continue; }
      if (res.status !== 429) break;
      const body = (await res.json().catch(() => ({}))) as { error?: { retryable?: boolean } };
      if (!body.error?.retryable) throw new Error("model allowance used up for now; try again later");
      await new Promise((r) => setTimeout(r, Math.min(15, Number(res!.headers.get("retry-after") ?? 10)) * 1000));
    }
    if (!res || res.status === 429) throw new Error("the model lane is busy; try again in a minute");
    if (!res.ok) throw new Error(`gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    return { text: d.choices[0].message.content.trim(), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  };
}
