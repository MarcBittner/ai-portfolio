import type { Payment } from "./domain";

export interface Triage {
  category: "fraud" | "duplicate-charge" | "kyc" | "fx" | "rewards" | "general";
  priority: "urgent" | "normal";
  actions: string[];
  reply: string;
}

export function triage(text: string, payments: Payment[], kycOpen: boolean): Triage {
  const t = text.toLowerCase();
  if (/(fraud|stolen|unauthori[sz]ed|not me|hacked)/.test(t)) {
    return {
      category: "fraud",
      priority: "urgent",
      actions: ["freeze card", "open risk case", "page on-call analyst"],
      reply: "We have frozen your card and opened a priority case. An analyst will contact you; do not share any codes.",
    };
  }
  if (/(twice|double|duplicate|charged again)/.test(t)) {
    const settled = payments.filter((p) => p.status === "settled");
    const seen = new Map<string, Payment>();
    for (const p of settled) {
      const k = `${p.from}-${p.to}-${p.amountMinor}`;
      if (seen.has(k)) {
        return {
          category: "duplicate-charge",
          priority: "normal",
          actions: ["refund candidate flagged", `ledger refs ${seen.get(k)!.id}, ${p.id}`],
          reply: `We found two identical settled payments (${seen.get(k)!.id} and ${p.id}); the second is flagged for refund.`,
        };
      }
      seen.set(k, p);
    }
    return {
      category: "duplicate-charge",
      priority: "normal",
      actions: ["no duplicate in ledger"],
      reply: "We checked your ledger and found no two identical settled payments. Retries with the same idempotency key are collapsed into one.",
    };
  }
  if (/(kyc|verify|verification|document|passport|identity)/.test(t)) {
    return {
      category: "kyc",
      priority: "normal",
      actions: [kycOpen ? "link open review case" : "no open case"],
      reply: kycOpen ? "Your identity check is with a reviewer; most are decided within one business day." : "Your identity check has no open case. Re-upload your document from the profile screen.",
    };
  }
  if (/(fx|exchange|rate|convert|currency)/.test(t)) {
    return { category: "fx", priority: "normal", actions: ["send live-quote link"], reply: "Rates include a 0.6% spread over mid-market; the quote is shown before you confirm." };
  }
  if (/(reward|points|cashback|tier)/.test(t)) {
    return { category: "rewards", priority: "normal", actions: ["show points breakdown"], reply: "You earn 1 point per $10 spent, 2x on FX and 3x on travel." };
  }
  return { category: "general", priority: "normal", actions: ["route to human agent"], reply: "Thanks, a support agent will pick this up." };
}
