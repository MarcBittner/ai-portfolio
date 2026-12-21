import { admin } from "./db";
import { dbFailure, Unavailable } from "./errors";
import type { BaseRec, Kind, World } from "./engine/types";
import { worldOf } from "./seed";

const worlds = new Map<Kind, Promise<World>>();

async function load(kind: Kind): Promise<World> {
  const a = admin();
  const recs = await a.from("records").select("raw").eq("dataset", kind).order("ord").limit(5000);
  if (recs.error) throw dbFailure("records", recs.error);
  const truth = await a.from("truth_key").select("id, entity, trap").eq("dataset", kind).limit(5000);
  if (truth.error) throw dbFailure("truth", truth.error);
  if (!recs.data.length) throw new Unavailable("data is not loaded yet");
  const entity: Record<string, string> = {}, trap: Record<string, string> = {};
  for (const t of truth.data) { entity[t.id] = t.entity; trap[t.id] = t.trap; }
  if (recs.data.some((r) => entity[(r.raw as BaseRec).id] === undefined)) throw new Unavailable("data is only partly loaded");
  return worldOf(kind, recs.data.map((r) => r.raw as BaseRec), entity, trap);
}

export function getWorld(kind: Kind): Promise<World> {
  let p = worlds.get(kind);
  if (!p) {
    p = load(kind);
    worlds.set(kind, p);
    p.catch(() => worlds.delete(kind));
  }
  return p;
}
