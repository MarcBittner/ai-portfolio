import { z } from "zod";
import type { Draft, Model } from "../core/ports.ts";

const Reply = z.object({
  choices: z.array(z.object({ message: z.object({ content: z.string() }) })).min(1),
  x_tier: z.string().optional(),
  x_label: z.string().optional(),
});

const SYSTEM = `You write one PostgreSQL SELECT for a payments support agent. Reply with SQL only, no words, no markdown.
Use only the tables and columns given. Amounts are in cents. Do not filter by platform: the system adds that.
payouts.status: paid, failed, in_transit, on_hold. payments.status: settled, failed, returned. payments.method: ach, card.
A value like {{email_1}} stands for a real one. Copy it as a quoted string: email = '{{email_1}}'.
Joins: merchants.id = merchant_id, payers.id = payments.payer_id, payments.id = ach_returns.payment_id, return_codes.code = ach_returns.code.
Always end ORDER BY with an id column.`;

export function gateway(url: string, timeoutMs = 12_000): Model {
  return {
    async draft(schema, question, refusal, visitor): Promise<Draft> {
      const messages = [
        { role: "system", content: SYSTEM },
        { role: "user", content: `Tables:\n${schema}\n\nQuestion: ${question}` },
        ...(refusal ? [{ role: "assistant", content: refusal.sql }, { role: "user", content: `That query was refused: ${refusal.reason} Send a corrected query.` }] : []),
      ];
      const r = await fetch(`${url.replace(/\/+$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "agent-sql-tenant-fence" },
        body: JSON.stringify({ messages, max_tokens: 400, temperature: 0 }),
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!r.ok) throw new Error(`gateway answered ${r.status}`);
      const reply = Reply.parse(await r.json());
      if (reply.x_tier === "offline") throw new Error("no model available");
      const content = reply.choices[0]!.message.content;
      const sql = (/```(?:sql)?\s*([\s\S]*?)```/i.exec(content)?.[1] ?? content).trim().replace(/;\s*$/, "");
      return { sql, by: reply.x_label ?? reply.x_tier ?? "the language model" };
    },
  };
}
