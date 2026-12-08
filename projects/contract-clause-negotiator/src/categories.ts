export interface Category {
  id: string;
  label: string;
  query: string;
  keywords: RegExp;
}

const c = (label: string, query: string, keywords: RegExp): Category => ({
  id: label.toLowerCase().replace(/[^a-z]+/g, "-"),
  label,
  query,
  keywords,
});

export const CATEGORIES: Category[] = [
  c("Cap On Liability", "liability shall not exceed aggregate amount paid limitation of liability consequential damages", /liability[^.]{0,200}(not exceed|limited to)|in no event[^.]{0,200}liable/i),
  c("Uncapped Liability", "limitation of liability shall not apply unlimited gross negligence willful misconduct indemnification breach confidentiality", /unlimited liability|limitation[^.]{0,80}(shall|will) not apply|without limitation of liability/i),
  c("Anti-Assignment", "may not assign this agreement without prior written consent", /(not|neither party)[^.]{0,80}assign/i),
  c("Change Of Control", "change of control merger acquisition sale of substantially all assets termination consent", /change (of|in) control/i),
  c("Termination For Convenience", "may terminate this agreement at any time without cause upon written notice for convenience", /terminate[^.]{0,160}(for convenience|without cause|for any reason)/i),
  c("Non-Compete", "shall not compete directly or indirectly competing products business during term", /not[^.]{0,80}compet/i),
  c("Exclusivity", "exclusive exclusively sole distributor shall not sell to any third party in the territory", /\bexclusive(ly)?\b/i),
  c("Renewal Term", "agreement shall automatically renew for successive renewal periods unless", /(automatically (be )?(renew|extend)|renewal term)/i),
  c("Notice Period To Terminate Renewal", "written notice of non-renewal at least days prior to expiration of the current term", /(notice[^.]{0,120}(not to renew|non-renewal)|prior to the (expiration|end)[^.]{0,80}term)/i),
  c("Governing Law", "this agreement shall be governed by and construed in accordance with the laws of the state", /governed by|governing law/i),
  c("License Grant", "hereby grants a non-exclusive license to use the software and trademarks", /grants?[^.]{0,120}licen[sc]e/i),
  c("Audit Rights", "right to audit inspect books and records upon reasonable notice", /\b(audit|inspect)[^.]{0,120}(records|books|accounts)|right to (audit|inspect)/i),
];
