export const COURTS_CONTRACT = "GraphQL: one query by party name, errors returned in the body";

export const LIEN_QUERY = `query Liens($name: String!) {
  party(name: $name) {
    name
    filings { kind docketNo creditor amountDollars filedDate }
  }
}`;

const KINDS: Record<string, string> = { JUDGMENT: "judgment", MECHANICS: "mechanics", FED_TAX: "federal_tax" };

export function normalizeCourts(json: string): unknown {
  const d = JSON.parse(json);
  if (d.errors?.length) throw new Error(`GraphQL: ${d.errors[0].message}`);
  const p = d.data?.party;
  return {
    name: p?.name,
    liens: (p?.filings ?? []).map((f: any) => ({
      type: KINDS[f.kind] ?? f.kind,
      docket: f.docketNo,
      creditor: f.creditor,
      amountCents: Math.round(f.amountDollars * 100),
      filed: f.filedDate,
    })),
  };
}
