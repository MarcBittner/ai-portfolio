import { createHash } from "node:crypto";
import { APPS } from "./data.ts";

export interface Asset { id: string; conceptId: string; name: string; kind: "video" | "image" | "playable"; sizeMB: number; tags: string[]; copy: string[]; origin: "upload" | "folder" | "seed" }
export interface Concept { id: string; appId: string; name: string; angle: string }

export const concepts: Concept[] = [
  { id: "k1", appId: "a1", name: "Wind-down ritual", angle: "calm evening routine" },
  { id: "k2", appId: "a1", name: "Sleep score", angle: "numbers you can improve" },
  { id: "k3", appId: "a3", name: "One more run", angle: "short sessions, high reward" },
];
export const assets: Asset[] = [
  { id: "s1", conceptId: "k1", name: "winddown_15s_v2.mp4", kind: "video", sizeMB: 38, tags: ["calm", "evening"], copy: ["Fall asleep faster tonight."], origin: "seed" },
  { id: "s2", conceptId: "k1", name: "winddown_static.png", kind: "image", sizeMB: 1, tags: ["calm"], copy: [], origin: "seed" },
  { id: "s3", conceptId: "k2", name: "score_reveal_9x16.mp4", kind: "video", sizeMB: 52, tags: ["data"], copy: ["See your sleep score by morning."], origin: "seed" },
  { id: "s4", conceptId: "k3", name: "run_playable.html", kind: "playable", sizeMB: 4, tags: ["arcade"], copy: [], origin: "seed" },
];

export const TEAM_FOLDER = [
  { name: "winddown_15s_v2.mp4", sizeMB: 38, kind: "video" as const },
  { name: "winddown_static.png", sizeMB: 2, kind: "image" as const },
  { name: "winddown_30s_cut.mp4", sizeMB: 71, kind: "video" as const },
  { name: "winddown_caption_pack.png", sizeMB: 3, kind: "image" as const },
];

export interface SyncPlan { added: string[]; changed: string[]; missing: string[] }

export function syncPlan(conceptId: string): SyncPlan {
  const mine = assets.filter((a) => a.conceptId === conceptId);
  const byName = new Map(mine.map((a) => [a.name, a]));
  const folder = new Set(TEAM_FOLDER.map((f) => f.name));
  return {
    added: TEAM_FOLDER.filter((f) => !byName.has(f.name)).map((f) => f.name),
    changed: TEAM_FOLDER.filter((f) => byName.has(f.name) && byName.get(f.name)!.sizeMB !== f.sizeMB).map((f) => f.name),
    missing: mine.filter((a) => !folder.has(a.name)).map((a) => a.name),
  };
}

export function applySync(conceptId: string): SyncPlan {
  if (conceptId !== "k1") throw new Error("only the 'Wind-down ritual' concept has a connected folder");
  const plan = syncPlan(conceptId);
  for (const f of TEAM_FOLDER) {
    const existing = assets.find((a) => a.conceptId === conceptId && a.name === f.name);
    if (existing && plan.changed.includes(f.name)) existing.sizeMB = f.sizeMB;
    else if (!existing) assets.push({ id: `s${assets.length + 1}`, conceptId, name: f.name, kind: f.kind, sizeMB: f.sizeMB, tags: [], copy: [], origin: "folder" });
  }
  return plan;
}

export const CHUNK = 256 * 1024;
const MAX_BYTES = 150 * 1024 * 1024;

interface Upload { id: string; conceptId: string; name: string; size: number; received: number; hash: ReturnType<typeof createHash>; sha256?: string; assetId?: string }
const uploads = new Map<string, Upload>();

export function startUpload(conceptId: string, name: string, size: number) {
  if (!concepts.some((c) => c.id === conceptId)) throw new Error("unknown concept");
  if (!/^[\w.\- ]{1,80}$/.test(name)) throw new Error("file name has characters we do not accept");
  if (!Number.isInteger(size) || size < 1 || size > MAX_BYTES) throw new Error(`size must be 1 to ${MAX_BYTES} bytes`);
  if (uploads.size >= 200) uploads.delete(uploads.keys().next().value!);
  const id = `u${Math.random().toString(36).slice(2, 10)}`;
  uploads.set(id, { id, conceptId, name, size, received: 0, hash: createHash("sha256") });
  return uploadStatus(id);
}

export function uploadStatus(id: string) {
  const u = uploads.get(id);
  if (!u) throw new Error("unknown upload");
  return { id: u.id, name: u.name, size: u.size, received: u.received, chunkSize: CHUNK, done: u.received === u.size, sha256: u.sha256 ?? null, assetId: u.assetId ?? null };
}

export class OffsetError extends Error {
  constructor(public expected: number) { super(`expected offset ${expected}`); }
}

export function appendChunk(id: string, offset: number, chunk: Buffer) {
  const u = uploads.get(id);
  if (!u) throw new Error("unknown upload");
  if (offset !== u.received) throw new OffsetError(u.received);
  if (u.received + chunk.length > u.size) throw new Error("chunk runs past the declared size");
  u.hash.update(chunk);
  u.received += chunk.length;
  if (u.received === u.size) {
    u.sha256 = u.hash.copy().digest("hex");
    const kind = /\.(mp4|mov)$/i.test(u.name) ? "video" : /\.html?$/i.test(u.name) ? "playable" : "image";
    const asset: Asset = { id: `s${assets.length + 1}`, conceptId: u.conceptId, name: u.name, kind, sizeMB: Math.max(1, Math.round(u.size / 1048576)), tags: [], copy: [], origin: "upload" };
    assets.push(asset);
    u.assetId = asset.id;
  }
  return uploadStatus(id);
}

export function conceptApp(conceptId: string) {
  const c = concepts.find((k) => k.id === conceptId);
  return c ? APPS.find((a) => a.id === c.appId) : undefined;
}
