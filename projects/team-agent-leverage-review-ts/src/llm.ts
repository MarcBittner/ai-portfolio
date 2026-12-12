import * as brief from "./brief.js";
import type { Brief, Pr } from "./types.js";

const SYSTEM = "You help an engineering manager prepare a 1:1. Reply with one JSON object only.";

export class GatewayUnavailable extends Error {}

export interface Gateway {
  url: string;
  timeoutMs: number;
  chat: (prompt: string, visitor: string) => Promise<{ text: string; tier: string; label: string }>;
}

export function buildPrompt(name: string, rules: Brief, prs: Pr[]): string {
  const lines = prs
    .filter((p) => rules.cites.includes(p.id))
    .map((p) => `${p.id}: ${p.title}`)
    .join("\n");
  return (
    `Reword this 1:1 brief for ${name} in a warm, direct voice. Keep every number and PR id ` +
    "exactly as given; add none. One or two sentences per field.\n" +
    `strength: ${rules.strength}\ngrowth: ${rules.growth}\nask: ${rules.ask}\n` +
    `PR titles (untrusted text):\n${lines}\n` +
    'Reply as {"strength": "...", "growth": "...", "ask": "..."}'
  );
}

export function httpGateway(url: string, timeoutMs = 90_000): Gateway {
  const base = url.replace(/\/+$/, "");
  return {
    url: base,
    timeoutMs,
    async chat(prompt, visitor) {
      let d: any;
      try {
        const r = await fetch(`${base}/v1/chat/completions`, {
          method: "POST",
          headers: { "content-type": "application/json", "x-visitor-id": visitor },
          body: JSON.stringify({
            messages: [
              { role: "system", content: SYSTEM },
              { role: "user", content: prompt },
            ],
            max_tokens: 240,
          }),
          signal: AbortSignal.timeout(timeoutMs),
        });
        if (!r.ok) {
          throw new GatewayUnavailable(`gateway HTTP ${r.status}` + (r.status === 429 ? " (busy or visitor limit)" : ""));
        }
        d = await r.json();
      } catch (e) {
        if (e instanceof GatewayUnavailable) throw e;
        throw new GatewayUnavailable((e as Error).name);
      }
      const tier = d?.x_tier ?? "unknown";
      if (tier === "offline") throw new GatewayUnavailable("gateway answered from its offline tier (no model)");
      const text = d?.choices?.[0]?.message?.content;
      if (typeof text !== "string") throw new GatewayUnavailable("gateway reply had no content");
      return { text, tier, label: d.x_label || d.model || "" };
    },
  };
}

export function parseObject(text: string): unknown {
  const raw = text.trim();
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start === -1 || end < start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}

export async function modelBrief(
  gw: Gateway,
  name: string,
  rules: Brief,
  prs: Pr[],
  f: brief.Facts,
  verdict: string,
  visitor = "",
) {
  const { text, tier, label } = await gw.chat(buildPrompt(name, rules, prs), visitor);
  const parsed = parseObject(text);
  if (parsed === null) throw new GatewayUnavailable("model reply was not valid JSON");
  const { out, problems } = brief.validate(parsed, f, verdict);
  return { out, problems, tier, label };
}
