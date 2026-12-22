import type { Alert, Proposal } from "./types.js";

const PROMPT =
  "Read each 911 message. Reply with JSON only: {\"facts\":[{\"id\":\"message id\",\"field\":\"type|people|injury|hazard|access\",\"value\":\"...\",\"quote\":\"exact words copied from that message\"}]}. " +
  "type is crash, fire, fall, gas, medical or threat. hazard is fire, smoke, fuel leak, gas or weapon. injury is not breathing, unconscious, bleeding, chest pain or hurt. Never guess.";

export function parseProposals(content: string): Proposal[] {
  const start = content.indexOf("{");
  const end = content.lastIndexOf("}");
  const facts: unknown = JSON.parse(content.slice(start, end + 1)).facts;
  if (!Array.isArray(facts)) throw new Error("no facts array");
  return facts.slice(0, 40).map((f) => ({
    alertId: String(f?.id ?? ""),
    field: String(f?.field ?? ""),
    value: String(f?.value ?? "").toLowerCase(),
    quote: String(f?.quote ?? ""),
  }));
}

export async function askModel(alerts: Alert[], base = process.env.LLM_GATEWAY_URL, timeoutMs = 45_000): Promise<Proposal[]> {
  if (!base) throw new Error("no model is configured");
  const response = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    signal: AbortSignal.timeout(timeoutMs),
    body: JSON.stringify({
      model: "default",
      temperature: 0,
      max_tokens: 400,
      messages: [
        { role: "system", content: PROMPT },
        { role: "user", content: alerts.map((a) => `${a.id}: ${a.note}`).join("\n") },
      ],
    }),
  });
  if (!response.ok) throw new Error(`model answered ${response.status}`);
  const body = (await response.json()) as { choices: { message: { content: string } }[] };
  return parseProposals(body.choices[0]!.message.content);
}
