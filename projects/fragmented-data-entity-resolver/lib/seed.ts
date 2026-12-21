import { admin } from "./db";
import { dbFailure } from "./errors";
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

async function count(table: string, kind: Kind): Promise<number> {
  const r = await admin().from(table).select("id", { count: "exact", head: true }).eq("dataset", kind);
  if (r.error) throw dbFailure(`count ${table}`, r.error);
  return r.count ?? 0;
}

const KINDS = Object.keys(SEED) as Kind[];
const complete = async (kind: Kind) =>
  (await count("records", kind)) === SEED[kind].records.length && (await count("truth_key", kind)) === SEED[kind].records.length;

let ready = false;

export async function seeded(): Promise<boolean> {
  if (ready) return true;
  for (const kind of KINDS) if (!(await complete(kind))) return false;
  ready = true;
  return true;
}

export async function ensureSeeded(): Promise<{ seeded: boolean; ms: number }> {
  const t = Date.now();
  let wrote = false;
  for (const kind of KINDS) {
    if (await complete(kind)) continue;
    const s = SEED[kind];
    const { error } = await admin().rpc("rs_seed", {
      p_dataset: kind,
      p_records: s.records,
      p_truth: s.records.map((r) => ({ id: r.id, entity: s.entity_of[r.id], trap: s.trap_of[r.id] ?? "" })),
    });
    if (error) throw dbFailure(`seed ${kind}`, error);
    wrote = true;
  }
  ready = true;
  return { seeded: wrote, ms: wrote ? Date.now() - t : 0 };
}
