import type { Exception } from "./types.ts";

const usd = (c: number) => `$${(c / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`;

export function examine(recorder: any, tax: any, courts: any): Exception[] {
  const released = new Set(recorder.instruments.filter((i: any) => i.type === "RELEASE").map((i: any) => i.releases));
  const found: Exception[] = [];
  for (const i of recorder.instruments) {
    if (i.type === "MORTGAGE" && !released.has(i.number)) {
      found.push({ code: "OPEN_MORTGAGE", text: `Mortgage ${i.number} to ${i.party}, ${usd(i.amountCents)}, has no recorded release` });
    }
  }
  for (const y of tax.years) {
    if (y.paidCents < y.billedCents) {
      found.push({ code: "TAX_DELINQUENT", text: `${y.year} property tax short by ${usd(y.billedCents - y.paidCents)}` });
    }
  }
  for (const l of courts.liens) {
    found.push({ code: "JUDGMENT_LIEN", text: `${l.type} lien ${l.docket}, ${l.creditor}, ${usd(l.amountCents)}` });
  }
  return found;
}
