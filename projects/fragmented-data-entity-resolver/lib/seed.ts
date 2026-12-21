import { admin } from "./db";
import { buildWorld } from "./engine/engine";
import { CUSTOMER } from "./engine/customer";
import { SPORTS } from "./engine/sports";
import type { BaseRec, Kind, World } from "./engine/types";
import seedData from "../seed/seed.json";

interface SeedSet { records: BaseRec[]; entity_of: Record<string, string>; trap_of: Record<string, string> }
const SEED = seedData as unknown as Record<Kind, SeedSet>;
export const SPECS = { customer: CUSTOMER, sports: SPORTS };

export function worldOf(kind: Kind, records: BaseRec[], entityOf: Record<string, string>, trapOf: Record<string, string>): World {
  return buildWorld(SPECS[kind], records, new Map(Object.entries(entityOf)), new Map(Object.entries(trapOf)));
}

export function worldFromSeed(kind: Kind): World {
  const s = SEED[kind];
  return worldOf(kind, s.records, s.entity_of, s.trap_of);
}

async function insert(table: string, rows: object[], chunk = 500) {
  for (let i = 0; i < rows.length; i += chunk) {
    const { error } = await admin().from(table).insert(rows.slice(i, i + chunk));
    if (error) throw new Error(`seed ${table}: ${error.message}`);
  }
}

export async function seeded(): Promise<boolean> {
  const r = await admin().from("records").select("id", { count: "exact", head: true });
  if (r.error) throw new Error(`count records: ${r.error.message}`);
  return (r.count ?? 0) > 0;
}

export async function ensureSeeded(): Promise<{ seeded: boolean; ms: number }> {
  const t = Date.now();
  if (await seeded()) return { seeded: false, ms: 0 };
  for (const table of ["truth_key", "records"]) {
    const { error } = await admin().from(table).delete().not("id", "is", null);
    if (error) throw new Error(`wipe ${table}: ${error.message}`);
  }
  for (const kind of Object.keys(SEED) as Kind[]) {
    const s = SEED[kind];
    await insert("records", s.records.map((r, ord) => ({ dataset: kind, ord, id: r.id, source: r.source, raw: r })));
    await insert("truth_key", s.records.map((r) => ({ dataset: kind, id: r.id, entity: s.entity_of[r.id], trap: s.trap_of[r.id] })));
  }
  return { seeded: true, ms: Date.now() - t };
}
