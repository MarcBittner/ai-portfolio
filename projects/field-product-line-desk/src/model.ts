// Optional model path. Any failure returns null and the caller keeps the local draft.
export async function modelTitle(note: string, visitor: string, fetchFn: typeof fetch = fetch): Promise<{ title: string; source: string } | null> {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return null;
  try {
    const r = await fetchFn(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        max_tokens: 40,
        messages: [
          { role: "system", content: "Write one short backlog item title (under 12 words) for this field observation. Title only." },
          { role: "user", content: note },
        ],
      }),
      signal: AbortSignal.timeout(20_000),
    });
    if (!r.ok) return null;
    const d = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const title = d.choices?.[0]?.message?.content?.trim().split("\n")[0]?.replace(/^["'*]+|["'*]+$/g, "").slice(0, 100);
    if (!title || d.x_tier === "offline") return null;
    return { title, source: d.x_label || d.x_tier || "model" };
  } catch {
    return null;
  }
}
