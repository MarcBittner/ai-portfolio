import { problem, template } from "@/lib/reply";
import { TICKETS } from "@/lib/tickets";

export async function POST(req: Request) {
  const body = (await req.json().catch(() => null)) as { id?: string } | null;
  const ticket = TICKETS.find((t) => t.id === body?.id);
  if (!ticket) return Response.json({ error: "Unknown question" }, { status: 400 });

  let checked = "Model unavailable";
  const gateway = process.env.LLM_GATEWAY_URL;
  if (gateway) {
    try {
      const res = await fetch(`${gateway.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "user-agent": "content-unstuck-desk" },
        signal: AbortSignal.timeout(30000),
        body: JSON.stringify({
          max_tokens: 180,
          messages: [
            {
              role: "system",
              content:
                "You answer a developer in a community forum. Three or four short plain sentences. Explain the cause given to you, keep every parameter name exactly. No code blocks, no links, no promises.",
            },
            { role: "user", content: `Developer: ${ticket.who}\nQuestion: ${ticket.message}\nCause and fix: ${ticket.cause}` },
          ],
        }),
      });
      const data = await res.json();
      if (res.ok && data.x_tier !== "offline") {
        const text = String(data.choices[0].message.content).trim();
        checked = problem(text, ticket);
        if (!checked)
          return Response.json({ text, source: data.x_label || "language model", checked: "Names the real fix, with no made-up links or code" });
      }
    } catch {
      checked = "Model unavailable";
    }
  }
  return Response.json({ text: template(ticket), source: "Written template (no model)", checked });
}
