import { Action, CHANNELS, Cond, Rule, Trigger } from "./types";

const money = (t: string): number | null => {
  const m = /\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k)?/i.exec(t);
  if (!m) return null;
  return Number(m[1].replace(/,/g, "")) * (m[2] ? 1000 : 1);
};

function trigger(c: string): Trigger {
  if (/overdue|unpaid|past due|late/.test(c)) return "invoice.overdue";
  if (/\bship(s|ped)?\b/.test(c) && /\b(when|after|once)\b/.test(c)) return "order.shipped";
  return "order.placed";
}

function conds(c: string, trig: Trigger): Cond[] {
  const out: Cond[] = [];
  for (const ch of CHANNELS) if (new RegExp(`\\b${ch}\\b`).test(c)) out.push({ field: "channel", op: "=", value: ch });
  if (/canad/.test(c)) out.push({ field: "country", op: "=", value: "CA" });
  if (trig === "invoice.overdue") {
    const d = /(\d+)\s+days/.exec(c);
    if (d) out.push({ field: "overdueDays", op: ">", value: Number(d[1]) });
  } else {
    const amt = money(c);
    if (amt !== null && /\b(over|above|more than|exceed)/.test(c)) out.push({ field: "total", op: ">", value: amt });
  }
  return out;
}

function actions(c: string, whole: string): { action: Action; arg: string }[] {
  const out: { action: Action; arg: string }[] = [];
  if (/\b(hold|wait|approv)/.test(c)) out.push({ action: "hold_for_approval", arg: /\bops\b|warehouse/.test(c) ? "ops" : /\bsales\b/.test(c) ? "sales" : "finance" });
  if (/invoice/.test(c) && /\b(post|sync|push|send|create)/.test(c)) out.push({ action: "post_invoice", arg: /xero/i.test(whole) ? "xero" : "qbo" });
  if (/\bduty|duties/.test(c)) out.push({ action: "add_line", arg: "duties" });
  if (/\b(notify|tell|alert|email|flag)\b/.test(c)) out.push({ action: "notify", arg: /\bops\b/.test(c) ? "ops" : /\bsales\b/.test(c) ? "sales" : "finance" });
  if (/\bship\b.*\b(with|via|using)\b|\b(with|via)\s+(ups|fedex|dhl)/.test(c)) {
    const carrier = /fedex/.test(c) ? "fedex" : /dhl/.test(c) ? "dhl" : "ups";
    out.push({ action: "create_shipment", arg: carrier });
  }
  return out;
}

export function parseAsk(ask: string): Rule[] {
  const rules: Rule[] = [];
  const clauses = ask.split(/(?<=[.;!?])\s+|,\s*(?:and|then)\s+|\balso\b/).map((s) => s.trim()).filter(Boolean);
  for (const clause of clauses) {
    const c = clause.toLowerCase();
    const trig = trigger(c);
    const cs = conds(c, trig);
    for (const a of actions(c, ask.toLowerCase())) rules.push({ trigger: trig, conds: cs, ...a, source: "parser", evidence: clause });
  }
  return rules;
}

export function openQuestions(rules: Rule[], ask: string): string[] {
  const q: string[] = [];
  for (const r of rules) {
    const has = (f: string) => r.conds.some((c) => c.field === f);
    if (r.action === "hold_for_approval" && !has("total")) q.push(`"${r.evidence}": is there a minimum order value for the hold?`);
    if (r.action === "post_invoice" && !/quickbooks|qbo|xero/i.test(ask)) q.push(`"${r.evidence}": which accounting system receives the invoice?`);
    if (r.trigger === "order.shipped" && !has("channel")) q.push(`"${r.evidence}": does this apply to every sales channel?`);
    if (r.action === "add_line" && !has("country")) q.push(`"${r.evidence}": which destinations owe duties?`);
  }
  return [...new Set(q)];
}
