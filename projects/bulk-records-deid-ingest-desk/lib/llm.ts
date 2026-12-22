export type Spot = { note: string; answer: string; tier: string; label: string };

const SYSTEM = "You check text for personal information. Reply YES or NO, then at most 8 words.";

export async function spotCheck(notes: string[], visitor: string): Promise<Spot[] | { unavailable: string }> {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return { unavailable: "No model gateway is configured in this deployment." };
  const out: Spot[] = [];
  for (const note of notes) {
    try {
      const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({
          messages: [{ role: "system", content: SYSTEM }, { role: "user", content: `Does this text contain a person's name, phone, email, SSN, date of birth or address?\n\n${note}` }],
          max_tokens: 20,
        }),
        signal: AbortSignal.timeout(45000),
      });
      if (res.status === 429) return { unavailable: "The shared model is rate limited right now; try again later." };
      if (!res.ok) return { unavailable: `The model gateway answered ${res.status}.` };
      const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
      out.push({ note, answer: d.choices[0].message.content.trim().split(/\s+/)[0], tier: d.x_tier ?? "unknown", label: d.x_label ?? "" });
    } catch {
      return { unavailable: "The model gateway did not answer in time." };
    }
  }
  return out;
}
