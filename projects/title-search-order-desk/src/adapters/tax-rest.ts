export const TAX_CONTRACT = "REST/JSON: GET by parcel, amounts as decimal strings, 503 while the county is posting";

export function normalizeTax(json: string): unknown {
  const d = JSON.parse(json);
  return {
    parcel: d.parcel_number,
    years: (d.tax_years ?? []).map((y: any) => ({
      year: Number(y.tax_year),
      billedCents: Math.round(Number(y.amount_billed) * 100),
      paidCents: Math.round(Number(y.amount_paid) * 100),
    })),
  };
}
