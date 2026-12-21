import { addDays, daysBetween, TODAY, transitDays } from "./db.ts";

export type Charity = { id: string; name: string; region: string; categories: string[]; cold_storage: boolean; hazmat_ok: boolean; tax_exempt_until: string; max_pallets_per_week: number; min_shelf_days: number };
export type Lot = { id: string; donor: string; item: string; category: string; units: number; units_per_pallet: number; remaining: number; unit_value_cents: number; meals_per_unit: number; expires: string; needs_cold: boolean; hazmat: boolean; region: string };
export type Check = { id: string; ok: boolean; detail: string };

export const palletsFor = (lot: Lot, units: number) => Math.ceil(units / lot.units_per_pallet);
export const deliveryDate = (lot: Lot, c: Charity) => addDays(TODAY, transitDays(lot.region, c.region));

/** Every rule that can stop a donation. `booked` is the pallets this charity already has coming this week. */
export function checks(lot: Lot, c: Charity, units: number, booked: number): Check[] {
  const delivery = deliveryDate(lot, c);
  const left = daysBetween(delivery, lot.expires);
  const pallets = palletsFor(lot, units);
  return [
    { id: "tax_exempt", ok: c.tax_exempt_until >= delivery, detail: c.tax_exempt_until >= delivery ? `status valid through ${c.tax_exempt_until}` : `tax-exempt status ends ${c.tax_exempt_until}, before delivery on ${delivery}` },
    { id: "category", ok: c.categories.includes(lot.category), detail: c.categories.includes(lot.category) ? `accepts ${lot.category}` : `does not accept ${lot.category}` },
    { id: "cold_chain", ok: !lot.needs_cold || c.cold_storage, detail: !lot.needs_cold ? "no cold chain needed" : c.cold_storage ? "has cold storage" : "needs cold storage and has none" },
    { id: "hazmat", ok: !lot.hazmat || c.hazmat_ok, detail: !lot.hazmat ? "not hazardous" : c.hazmat_ok ? "cleared for hazardous goods" : "not cleared for hazardous goods" },
    { id: "shelf_life", ok: left >= c.min_shelf_days, detail: `${left} days of shelf life at delivery, needs ${c.min_shelf_days}` },
    { id: "capacity", ok: booked + pallets <= c.max_pallets_per_week, detail: `${booked + pallets} of ${c.max_pallets_per_week} pallets this week` },
    { id: "quantity", ok: units > 0 && units <= lot.remaining, detail: `${units} of ${lot.remaining} units left in the lot` },
  ];
}

export const failed = (cs: Check[]) => cs.filter((c) => !c.ok);
