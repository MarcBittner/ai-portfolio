// Stand-in for the legacy .NET service and its SQL Server procedure: no .NET or SQL Server runs here.
import type { Item, Promo, StorePrice } from "./data.ts";

// .NET Math.Round defaults to MidpointRounding.ToEven.
export function bankersDiv(n: number, d: number): number {
  const q = Math.floor(n / d);
  const twice = (n - q * d) * 2;
  return twice > d || (twice === d && q % 2 === 1) ? q + 1 : q;
}

export function legacyPrice(item: Item, store: StorePrice | undefined, promos: Promo[]): number {
  if (item.kind === "fuel") {
    const mills = item.costMills + item.marginMills + item.taxMills;
    return Math.floor(mills / 10) * 10 + 9;
  }
  // ISNULL(NULLIF(Override, 0), ZonePrice)
  const base = store?.overrideMills ? store.overrideMills : item.zoneMills;
  // SQL_Latin1_General_CP1_CI_AS compares SKUs without case.
  const promo = promos.find((p) => p.sku.toLowerCase() === item.sku.toLowerCase());
  return bankersDiv((base / 10) * (100 - (promo?.pct ?? 0)), 100) * 10;
}
