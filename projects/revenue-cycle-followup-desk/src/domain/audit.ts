import { createHash } from "node:crypto";

export interface Entry {
  seq: number;
  at: string;
  actor: string;
  role: string;
  action: string;
  claimNo: string | null;
  detail: string;
  prevHash: string;
}

export const GENESIS = "0".repeat(64);

export const sha256 = (text: string) => createHash("sha256").update(text).digest("hex");

export const entryHash = (e: Entry) =>
  sha256(JSON.stringify([e.seq, e.at, e.actor, e.role, e.action, e.claimNo, e.detail, e.prevHash]));

export function verifyChain(entries: (Entry & { hash: string })[]): { ok: boolean; checked: number; brokenAt: number | null } {
  let prev = GENESIS;
  for (let i = 0; i < entries.length; i++) {
    const e = entries[i];
    if (e.seq !== i + 1 || e.prevHash !== prev || e.hash !== entryHash(e)) return { ok: false, checked: i, brokenAt: e.seq };
    prev = e.hash;
  }
  return { ok: true, checked: entries.length, brokenAt: null };
}
