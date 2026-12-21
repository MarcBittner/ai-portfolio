import type { Engine } from "./payments";

export interface SettlementRow { paymentId: string; currency: string; amount: number }
export interface Break { paymentId: string; kind: "missing_in_provider_file" | "missing_in_ledger" | "amount_mismatch"; ledger?: number; provider?: number; fix: string }

export function reconcile(e: Engine, file: SettlementRow[]): { matched: number; breaks: Break[] } {
  const breaks: Break[] = [];
  let matched = 0;
  const seen = new Set<string>();
  for (const r of file) {
    seen.add(r.paymentId);
    const p = e.payments.get(r.paymentId);
    if (!p || p.status !== "settled") {
      breaks.push({ paymentId: r.paymentId, kind: "missing_in_ledger", provider: r.amount, fix: "provider paid out but the ledger shows no settlement: check for a lost webhook, then post the settle entry" });
    } else if (p.quote.localMinor !== r.amount) {
      breaks.push({ paymentId: r.paymentId, kind: "amount_mismatch", ledger: p.quote.localMinor, provider: r.amount, fix: "amounts differ: hold the payout, raise with the provider, post a correcting entry, never edit the original" });
    } else matched++;
  }
  for (const p of e.payments.values()) {
    if (p.status === "settled" && !seen.has(p.id)) {
      breaks.push({ paymentId: p.id, kind: "missing_in_provider_file", ledger: p.quote.localMinor, fix: "ledger says settled but the provider file has no row: possible early webhook or unpaid; re-query the provider" });
    }
  }
  return { matched, breaks };
}

export function providerFile(e: Engine, tamper: boolean): SettlementRow[] {
  const rows: SettlementRow[] = [];
  for (const p of e.payments.values()) if (p.status === "settled") rows.push({ paymentId: p.id, currency: p.quote.to, amount: p.quote.localMinor });
  if (tamper && rows[0]) rows[0] = { ...rows[0], amount: rows[0].amount + 100 };
  if (tamper) rows.push({ paymentId: "pay_ghost", currency: "THB", amount: 12000 });
  return rows;
}
