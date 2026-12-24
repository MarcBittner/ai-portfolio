import type { MemStore } from "../platform/memstore.ts";

/** An invented parcel company: three graphs, eight environments, fourteen parts. */
export const COMPANY: Record<string, { environments: string[]; parts: string[] }> = {
  shop: { environments: ["dev", "prod", "staging"], parts: ["accounts", "catalog", "orders", "payments", "reviews", "search"] },
  logistics: { environments: ["prod", "staging"], parts: ["depots", "routes", "shipments", "tracking"] },
  backoffice: { environments: ["prod", "sandbox", "staging"], parts: ["invoices", "notes", "reports", "staff"] },
};

const title = (s: string) => s[0]!.toUpperCase() + s.slice(1);
export const partSchema = (part: string, version = 1) =>
  `type ${title(part)} @key(fields: "id") {\n  id: ID!\n  name: String!\n  revision${version}: Int\n}\n\nextend type Query {\n  ${part}(first: Int = 10): [${title(part)}!]\n}`;

export function seedPlatform(store: MemStore, org: string) {
  const { platform } = store.org(org);
  for (const [graph, { environments, parts }] of Object.entries(COMPANY)) {
    platform.graphs.set(graph, new Map(environments.map((e) => [e, {
      routing: `https://${e}.${graph}.example`, parts: new Map(parts.map((p) => [p, { version: 1, schema: partSchema(p) }])),
    }])));
  }
}
