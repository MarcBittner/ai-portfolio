export class GatewayUnavailable extends Error {}

export interface Gateway {
  chat: (prompt: string, visitor: string) => Promise<{ text: string; tier: string; label: string }>;
}

const SYSTEM = "You help faculty read an assessment proposal. Reply with one sentence of plain text only.";

export function httpGateway(url: string, timeoutMs = 90_000): Gateway {
  const base = url.replace(/\/+$/, "");
  return {
    async chat(prompt, visitor) {
      let d: any;
      try {
        const r = await fetch(`${base}/v1/chat/completions`, {
          method: "POST",
          headers: { "content-type": "application/json", "x-visitor-id": visitor },
          body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: prompt }], max_tokens: 120 }),
          signal: AbortSignal.timeout(timeoutMs),
        });
        if (!r.ok) throw new GatewayUnavailable(`gateway HTTP ${r.status}` + (r.status === 429 ? " (busy or visitor limit)" : ""));
        d = await r.json();
      } catch (e) {
        if (e instanceof GatewayUnavailable) throw e;
        throw new GatewayUnavailable((e as Error).name);
      }
      const tier = d?.x_tier ?? "unknown";
      if (tier === "offline") throw new GatewayUnavailable("gateway answered from its offline tier (no model)");
      const text = d?.choices?.[0]?.message?.content;
      if (typeof text !== "string") throw new GatewayUnavailable("gateway reply had no content");
      return { text: text.trim(), tier, label: d.x_label || d.model || "" };
    },
  };
}
