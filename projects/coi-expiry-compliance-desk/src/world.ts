import { generate, todayIso } from "./data.ts";
import { Collection } from "./store.ts";
import type { World } from "./schema.ts";

export function buildWorld(today = todayIso(), vendorsPerTenant = 250, historyYears = 8): World {
  const d = generate(today, vendorsPerTenant, historyYears);
  const certificates = new Collection("certificates", d.certificates);
  certificates.ensureIndex("vendorId");
  return {
    today,
    tenants: new Collection("tenants", d.tenants),
    vendors: new Collection("vendors", d.vendors),
    certificates,
    renewals: [],
  };
}
