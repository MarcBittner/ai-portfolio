import { FIELDS, Values } from "./types";

export type ModelReply = { text: string; tier: string; label: string };
export type Chat = (system: string, prompt: string, visitor: string) => Promise<ModelReply>;

export function gatewayChat(base = process.env.LLM_GATEWAY_URL ?? ""): Chat {
  return async (system, prompt, visitor) => {
    if (!base) throw new Error("no model gateway configured");
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 200 }),
      signal: AbortSignal.timeout(60_000),
    });
    if (!res.ok) throw new Error(`model gateway answered HTTP ${res.status}`);
    const body = (await res.json()) as { x_tier?: string; x_label?: string; model?: string; choices: { message: { content: string } }[] };
    if (body.x_tier === "offline") throw new Error("no model was available");
    return { text: body.choices[0].message.content, tier: body.x_tier ?? "unknown", label: body.x_label ?? body.model ?? "" };
  };
}

export const SYSTEM =
  "You read a property deed. Reply with one JSON object only, with the keys deedType, grantor, grantee, parcelId, deedDate, price. " +
  "Copy each value exactly as written in the deed. Use null when the deed does not state it. grantor is the seller, grantee is the buyer.";

export function parseModel(raw: string): Values {
  const m = /\{[\s\S]*\}/.exec(raw);
  if (!m) throw new Error("the model reply had no JSON");
  let obj: Record<string, unknown>;
  try {
    obj = JSON.parse(m[0]);
  } catch {
    throw new Error("the model reply was not valid JSON");
  }
  const out: Values = {};
  for (const f of FIELDS) {
    const v = obj[f];
    if (typeof v === "string" && v.trim() && v.trim().toLowerCase() !== "null") out[f] = v.trim().slice(0, 200);
  }
  return out;
}
