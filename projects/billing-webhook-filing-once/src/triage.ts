import { MERCHANT_RECORDS, type Engine, type Filing } from "./engine.ts";

export const ACTIONS = ["use_tax_id_on_record", "retry", "escalate"] as const;
export type Action = (typeof ACTIONS)[number];
export type Proposal = { action: Action; reason: string; source: string };

const SYSTEM =
  'A tax filing failed. Pick one action and reply with only JSON like {"action":"retry","reason":"short sentence"}. ' +
  'If the error says the tax id was rejected and a tax id is on record: "use_tax_id_on_record". ' +
  'If the error is a timeout or 503: "retry". Otherwise: "escalate".';

export function rules(f: Filing): Proposal {
  const source = "keyword rules (no model)";
  if (/tax id/i.test(f.last_error ?? "") && MERCHANT_RECORDS[f.merchant])
    return { action: "use_tax_id_on_record", reason: "The authority rejected the tax id and the merchant record has one.", source };
  if (/503|timed out/i.test(f.last_error ?? "")) return { action: "retry", reason: "The error looks temporary.", source };
  return { action: "escalate", reason: "No safe automatic fix.", source };
}

// Small models often drop the quotes, so read the two fields without requiring valid JSON.
export function parseProposal(text: string, source: string): Proposal | null {
  const action = text.match(/"?action"?\s*:\s*"?([a-z_]+)/i)?.[1] as Action | undefined;
  if (!action || !ACTIONS.includes(action)) return null;
  const reason = text.match(/"?reason"?\s*:\s*"([^"]*)"/i)?.[1] ?? "";
  return { action, reason: reason.slice(0, 200), source };
}

export async function propose(f: Filing, useModel: boolean): Promise<Proposal> {
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  const fallback = (why: string) => ({ ...rules(f), source: `keyword rules (${why})` });
  if (!useModel) return rules(f);
  if (!url) return fallback("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: SYSTEM },
          { role: "user", content: `Error: ${f.last_error}\nTax id sent: ${f.tax_id}\nMerchant record has a tax id: ${MERCHANT_RECORDS[f.merchant] ? "yes" : "no"}` },
        ],
        max_tokens: 60,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 90_000)),
    });
    if (!res.ok) return fallback(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return fallback("model offline");
    const source = `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}`;
    return parseProposal(String(data.choices?.[0]?.message?.content ?? ""), source) ?? fallback("model reply was not usable");
  } catch {
    return fallback("model did not answer");
  }
}

/** Code decides whether the proposed action may run. The model never supplies a tax id or an amount. */
export function gate(f: Filing, action: Action): { allowed: boolean; why: string } {
  if (f.status !== "dead") return { allowed: false, why: "only a dead-lettered filing can be changed" };
  if (action === "retry" && !/503|timed out/i.test(f.last_error ?? ""))
    return { allowed: false, why: "the same request would be rejected again" };
  if (action === "use_tax_id_on_record") {
    const onRecord = MERCHANT_RECORDS[f.merchant];
    if (!onRecord) return { allowed: false, why: "no tax id on the merchant record" };
    if (onRecord === f.tax_id) return { allowed: false, why: "the filing already used the id on record" };
    return { allowed: true, why: `will send ${onRecord} from the merchant record, after a person approves` };
  }
  if (action === "escalate") return { allowed: true, why: "stays on the dead-letter list for a person" };
  return { allowed: true, why: "temporary fault, safe to retry with the same idempotency key" };
}

export async function approve(engine: Engine, id: number, action: Action) {
  const f = (await engine.filings()).find((x) => x.id === id);
  if (!f) return { applied: false, why: "no such filing" };
  const verdict = gate(f, action);
  if (!verdict.allowed || action === "escalate") return { applied: false, why: verdict.why };
  const taxId = action === "use_tax_id_on_record" ? MERCHANT_RECORDS[f.merchant] : f.tax_id;
  await engine.db.query("update filings set status = 'queued', tax_id = $2, attempts = 0, run_after = $3, last_error = null where id = $1", [id, taxId, engine.clock]);
  await engine.log("operator", "approved", `${action} on filing ${id}`);
  await engine.drain();
  return { applied: true, why: verdict.why };
}
