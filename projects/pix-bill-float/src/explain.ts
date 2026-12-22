import { brl, type Decision } from "./credit.js";

export interface Explanation { text: string; source: string }

export function ruleText(d: Decision): string {
  const failed = d.checks.filter((c) => !c.ok);
  return d.approved
    ? `Approved. You pay ${brl(d.totalCents)} within ${d.days} days, including a ${brl(d.feeCents)} fee.`
    : `Not approved for this payment: ${failed.map((c) => `${c.rule.toLowerCase()} failed (${c.detail})`).join("; ")}.`;
}

/** The model only rewords a decision already made by the rules; it cannot change it. */
export async function explain(d: Decision, base = process.env.LLM_GATEWAY_URL, fetcher: typeof fetch = fetch): Promise<Explanation> {
  const rules = ruleText(d);
  const fallback = { text: rules, source: "Rules text (no model answered)" };
  if (!base) return fallback;
  const { masked, amounts } = mask(rules);
  try {
    const res = await fetcher(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "Reword this credit decision for a small-business owner in two short sentences of plain English. Keep every [A], [B] tag and every number exactly as written. Do not add promises or advice." },
          { role: "user", content: masked },
        ],
        max_tokens: 90, temperature: 0,
      }),
      signal: AbortSignal.timeout(30_000),
    });
    if (!res.ok) return fallback;
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const text = unmask(body.choices?.[0]?.message?.content?.trim() ?? "", masked, amounts);
    if (text === null) return { ...fallback, source: "Rules text (model answer rejected: amounts or numbers changed)" };
    return { text, source: `Model: ${body.x_label || body.x_tier || "unlabelled tier"}` };
  } catch {
    return fallback;
  }
}

/** Amounts are hidden from the model so it cannot reformat or alter them. */
export function mask(text: string): { masked: string; amounts: string[] } {
  const amounts: string[] = [];
  const masked = text.replace(/-?R\$ [\d.]+,\d\d/g, (m) => `[${String.fromCharCode(64 + amounts.push(m))}]`);
  return { masked, amounts };
}

export function unmask(answer: string, masked: string, amounts: string[]): string | null {
  const tags = (s: string) => new Set(s.match(/\[[A-Z]\]/g) ?? []);
  const nums = (s: string) => new Set(s.match(/\d+(?:[.,]\d+)*/g) ?? []);
  const given = tags(masked);
  const used = tags(answer);
  const known = nums(masked);
  if (!answer || /R\$/.test(answer) || used.size !== given.size || [...used].some((t) => !given.has(t))) return null;
  if ([...nums(answer)].some((n) => !known.has(n))) return null;
  return answer.replace(/\[([A-Z])\]/g, (_, c: string) => amounts[c.charCodeAt(0) - 65] ?? "");
}
