export type Severity = "high" | "medium" | "low";
export interface Verdict { severity: Severity; why: string; position: string }

const num = (text: string, unit: string): number | null => {
  const m = text.match(new RegExp(`(\\d{1,4})\\)?[\\s-]*(?:calendar |business )?${unit}`, "i"));
  return m ? Number(m[1]) : null;
};
const mutual = (t: string) => /(either party|each party|neither party|both parties|mutual)/i.test(t);
const v = (severity: Severity, why: string, position: string): Verdict => ({ severity, why, position });

const RULES: Record<string, (t: string) => Verdict | null> = {
  "Cap On Liability": (t) =>
    /(not exceed|limited to|in no event)/i.test(t) && !mutual(t)
      ? v("medium", "The liability cap protects one side only.", "Each party's total liability shall not exceed the fees paid in the 12 months before the claim.")
      : null,
  "Uncapped Liability": (t) =>
    /(unlimited|without (any )?limit|(shall|will) not apply)/i.test(t)
      ? v("high", "Some liability is uncapped.", "Each party's total liability shall not exceed the fees paid in the 12 months before the claim.")
      : null,
  "Anti-Assignment": (t) =>
    /assign/i.test(t) && !/not (be )?unreasonably withheld/i.test(t)
      ? v("medium", "Assignment needs consent with no reasonableness limit.", "Neither party may assign without the other's consent, not to be unreasonably withheld, except to a successor to substantially all of its business.")
      : null,
  "Change Of Control": (t) =>
    /change (of|in) control|merger/i.test(t) && /terminat|consent/i.test(t)
      ? v("medium", "A merger or acquisition can end the agreement or needs consent.", "A change of control of either party does not require consent and does not give a right to terminate.")
      : null,
  "Termination For Convenience": (t) =>
    /terminat/i.test(t) && /(convenience|without cause|any reason)/i.test(t) && !mutual(t)
      ? v("high", "Only one side may walk away without cause.", "Either party may terminate this Agreement for convenience on 30 days written notice.")
      : null,
  "Non-Compete": (t) =>
    /compet/i.test(t) && /(not|neither)/i.test(t)
      ? v("high", `Restricts who you can work with${num(t, "years?") ? ` for ${num(t, "years?")} years` : ""}.`, "Delete the non-compete. Confidentiality obligations are sufficient protection.")
      : null,
  Exclusivity: (t) =>
    /\bexclusive(ly)?\b/i.test(t) && !/non-exclusive/i.test(t) && !/exclusive (jurisdiction|remedy|venue|property)/i.test(t)
      ? v("high", "Locks you to one supplier or channel.", "Nothing in this Agreement restricts either party from working with any third party.")
      : null,
  "Renewal Term": (t) => {
    if (!/automatic/i.test(t)) return null;
    const years = num(t, "years?") ?? (num(t, "months?") ?? 0) / 12;
    return v(years > 1 ? "high" : "medium", `Renews automatically${years ? ` for ${years}-year periods` : ""}.`, "This Agreement renews for successive 12 month terms unless either party gives 30 days notice of non-renewal.");
  },
  "Notice Period To Terminate Renewal": (t) => {
    const days = num(t, "days");
    return days && days > 60 && /(renew|expir)/i.test(t)
      ? v("high", `Missing a ${days}-day notice window renews the contract.`, "Either party may prevent renewal by giving 30 days written notice before the current term ends.")
      : null;
  },
  "Governing Law": (t) =>
    /govern/i.test(t) && /laws? of/i.test(t) ? v("low", "Check that the chosen law and courts are acceptable.", "This Agreement is governed by the laws of the State of Delaware.") : null,
  "License Grant": (t) =>
    /(perpetual|irrevocable|royalty-free)/i.test(t) && /licen[sc]e/i.test(t)
      ? v("medium", "The licence is perpetual, irrevocable or royalty-free.", "The licence is non-exclusive, limited to the term, and ends on termination.")
      : null,
  "Audit Rights": (t) => {
    if (!/(audit|inspect)/i.test(t) || (/(once|one time) (per|each|in any)/i.test(t) && /notice/i.test(t))) return null;
    return v(/(at any time|without notice)/i.test(t) ? "high" : "low", "Audit rights are not limited in frequency or notice.", "Audits are limited to once per year, on 30 days written notice, during business hours.");
  },
};

export const positionFor = (category: string, text: string): Verdict | null => RULES[category]?.(text) ?? null;
