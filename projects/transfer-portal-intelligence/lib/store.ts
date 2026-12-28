import { sb } from "./db";
import type { Ctx } from "./ui";

/** Shared, visitor-private documents. One visitor plays every role, so what the player fixes here is what the coach sees. */
export interface BoardItem { id: string; name: string; pos: string; column: BoardColumn; why: string; by: string; at: string }
export type BoardColumn = "watching" | "talking" | "offer" | "signed";
export interface Flag { id: string; athleteId: string; name: string; field: string; from: string; to: string; by: "player" | "coach"; day: number; status: "open" | "fixed" | "kept"; answer?: string; answeredDay?: number }
export interface Claim { agency: string; agencyDay?: number; playerDay?: number; programDay?: number; disputedBy?: string; answer?: "confirmed" | "refused" }
export interface Message { from: "coach" | "agency" | "player" | "system"; text: string; day: number }
export interface Thread { id: string; athleteId: string | null; subject: string; between: string[]; messages: Message[] }
export interface Me {
  claimed: boolean; claimedDay?: number; enteringSoon: boolean; entered: boolean; enteredDay?: number;
  story: Record<string, string>; film: { title: string; season: string; shown: boolean }[]; academics: "me" | "asked" | "programs"; hiddenFrom: string[]; wants: string[];
}
export interface Stores {
  board: { items: BoardItem[] };
  flags: { items: Flag[] };
  claims: Record<string, Claim>;
  threads: { items: Thread[] };
  me: Record<string, Me>;
  gm: Record<string, unknown>;
  program: { shareNeeds: boolean };
}
export const DEFAULTS: Stores = { board: { items: [] }, flags: { items: [] }, claims: {}, threads: { items: [] }, me: {}, gm: {}, program: { shareNeeds: false } };

/** Callers change what they get, so the defaults are copied whole: a shared list would carry one visitor's cards over to the next. */
export const withDefaults = <K extends keyof Stores>(key: K, saved?: Partial<Stores[K]>): Stores[K] => ({ ...structuredClone(DEFAULTS[key]), ...(saved ?? {}) });

export async function read<K extends keyof Stores>(key: K): Promise<Stores[K]> {
  const { data, error } = await (await sb()).from("vstate").select("data").eq("key", key).maybeSingle();
  if (error) throw new Error(`read ${key}: ${error.message}`);
  return withDefaults(key, data?.data as Stores[K] | undefined);
}
export async function readAll(): Promise<Stores> {
  const { data, error } = await (await sb()).from("vstate").select("key, data");
  if (error) throw new Error(`read all: ${error.message}`);
  const out = structuredClone(DEFAULTS) as unknown as Record<string, unknown>;
  for (const r of data ?? []) if (r.key in out) out[r.key] = { ...(out[r.key] as object), ...(r.data as object) };
  return out as unknown as Stores;
}
export async function write<K extends keyof Stores>(c: Ctx, key: K, data: Stores[K]): Promise<void> {
  const { error } = await (await sb()).from("vstate").upsert({ visitor: c.vid, key, data, updated_at: new Date().toISOString() }, { onConflict: "visitor,key" });
  if (error) throw new Error(`write ${key}: ${error.message}`);
}
export interface LogRow { id: number; day: number; actor: string; kind: string; ref: string | null; text: string; at: string }
export async function log(c: Ctx, actor: string, kind: string, text: string, ref: string | null = null): Promise<void> {
  const { error } = await (await sb()).from("vlog").insert({ visitor: c.vid, day: c.day, actor, kind, text, ref });
  if (error) throw new Error(`log: ${error.message}`);
}
export async function logs(limit = 30, ref?: string): Promise<LogRow[]> {
  let q = (await sb()).from("vlog").select("id, day, actor, kind, ref, text, at").order("id", { ascending: false }).limit(limit);
  if (ref) q = q.eq("ref", ref);
  const { data, error } = await q;
  if (error) throw new Error(`logs: ${error.message}`);
  return (data ?? []) as LogRow[];
}
