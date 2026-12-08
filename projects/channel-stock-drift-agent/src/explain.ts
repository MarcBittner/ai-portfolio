import { Finding, NoteCause, NoteVerdict } from "./reconcile";

export type Ask = (system: string, user: string) => Promise<{ text: string; tier: string; label: string }>;
export interface Explanation { text: string; by: "model" | "template"; tier?: string; label?: string; note?: string }

const WORDS = ["manual_edit", "pack_size_mapping", "unknown"] as const;

export async function classifyWithModel(note: string, ask: Ask): Promise<NoteVerdict> {
  try {
    const r = await ask(
      "A seller's stock count on a sales channel no longer matches the warehouse. From the channel's activity note, name the cause. Answer with exactly one of: manual_edit (someone typed a new count), pack_size_mapping (the channel counts packs or cartons, not single units), unknown.",
      note,
    );
    const w = WORDS.find((x) => r.text.toLowerCase().includes(x));
    if (!w) return { cause: "unknown", by: "none", tier: r.tier, label: r.label, error: "model answer was not one of the allowed causes" };
    return { cause: w as NoteCause, by: "model", tier: r.tier, label: r.label };
  } catch (e) {
    return { cause: "unknown", by: "none", error: e instanceof Error ? e.message : String(e) };
  }
}

export function template(f: Finding): string {
  const x = f.facts;
  switch (f.kind) {
    case "missed_order": return `The master ledger shows ${x.master} of ${x.sku} but ${x.true_count} are really left. A marketplace order never arrived as a webhook, so the sale was not counted.`;
    case "double_applied": return `The master ledger shows ${x.master} of ${x.sku} but ${x.true_count} are really left. The same order was delivered twice with different event ids and counted twice.`;
    case "oversold": return `${x.sold} units of ${x.sku} were sold against ${x.in_stock} in stock, so ${x.short_by} orders cannot be filled. This needs a person: backorder or cancel.`;
    case "stale_push": return `${x.channel} still shows ${x.shown} of ${x.sku} but ${x.true_count} are left. Its API refused ${x.rejected_attempts} updates and the retries ran out.`;
    case "manual_edit": return `${x.channel} shows ${x.shown} of ${x.sku}; the warehouse count is ${x.true_count}. Someone changed the count by hand on the channel.`;
    case "pack_size_mapping": return `${x.channel} shows ${x.shown} of ${x.sku} against ${x.true_count} units in the warehouse. The channel counts packs, so pushing the unit count would be wrong. Fix the pack-size mapping instead.`;
    default: return `${x.channel ?? "The master ledger"} differs for ${x.sku} (shows ${x.shown ?? x.master}, expected ${x.true_count}) and nothing on record explains it. A person should look.`;
  }
}

const nums = (s: string) => s.match(/\d+/g) ?? [];

export async function explain(f: Finding, ask?: Ask): Promise<Explanation> {
  const fallback: Explanation = { text: template(f), by: "template" };
  if (!ask) return fallback;
  const facts = Object.entries(f.facts).map(([k, v]) => `${k}=${v}`).join("; ");
  try {
    const r = await ask(
      "Write ONE plain sentence for a support agent explaining this stock discrepancy. Use only the numbers given. Do not suggest actions.",
      `${f.title}. ${facts}. ${f.evidence.join(" ")}`.slice(0, 600),
    );
    const allowed = new Set(nums(`${facts} ${f.evidence.join(" ")} ${f.sku}`));
    const bad = nums(r.text).filter((n) => !allowed.has(n));
    const text = r.text.trim();
    if (!text || text.length > 400 || bad.length) {
      return { ...fallback, tier: r.tier, label: r.label, note: bad.length ? `model stated numbers not in the evidence (${bad.join(", ")}); template used` : "model answer unusable; template used" };
    }
    return { text, by: "model", tier: r.tier, label: r.label };
  } catch (e) {
    return { ...fallback, note: `model unavailable (${e instanceof Error ? e.message : e}); template used` };
  }
}
