export type Item = { sku: string; name: string; kind: "fuel" | "shop"; zoneMills: number; costMills: number; marginMills: number; taxMills: number };
export type StorePrice = { sku: string; store: string; overrideMills: number | null };
export type Promo = { sku: string; pct: number };
export type Tenant = { id: string; name: string; stores: string[]; items: Item[]; overrides: StorePrice[]; promos: Promo[] };

const shop = (sku: string, name: string, zoneMills: number): Item => ({ sku, name, kind: "shop", zoneMills, costMills: 0, marginMills: 0, taxMills: 0 });
const fuel = (sku: string, name: string, costMills: number, marginMills: number, taxMills: number): Item => ({ sku, name, kind: "fuel", zoneMills: 0, costMills, marginMills, taxMills });

function tenant(id: string, name: string, k: number): Tenant {
  const stores = [1, 2, 3].map((n) => `${id}-${n}`);
  return {
    id,
    name,
    stores,
    items: [
      fuel("UNL87", "Unleaded 87", 2411 + k * 13, 250, 574),
      fuel("PREM93", "Premium 93", 2893 + k * 17, 300, 574),
      fuel("DSL", "Diesel", 2766 + k * 11, 280, 682),
      shop("cff-12", "Coffee 12oz", 1500 + k * 100),
      shop("WTR-1L", "Water 1L", 1690),
      shop("ENG-OIL", "Motor oil 1qt", 8450 + k * 40),
      shop("CHIPS", "Chips", 2290),
      shop("SUB-6", "6in sub", 5750 + k * 60),
    ],
    overrides: [
      { sku: "WTR-1L", store: stores[0], overrideMills: 1490 },
      { sku: "CHIPS", store: stores[1], overrideMills: 0 },
      { sku: "SUB-6", store: stores[2], overrideMills: null },
    ],
    promos: [
      { sku: "CFF-12", pct: 10 },
      { sku: "WTR-1L", pct: 50 },
      { sku: "ENG-OIL", pct: 10 },
    ],
  };
}

export const TENANTS: Tenant[] = [tenant("harbor-fuel", "Harbor Fuel & Market", 0), tenant("mesa-stop", "Mesa Stop", 1), tenant("north-pump", "North Pump Co", 2)];
