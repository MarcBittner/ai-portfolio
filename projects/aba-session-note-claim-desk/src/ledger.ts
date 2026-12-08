import { createHash } from "node:crypto";
import { adjudicate } from "./adjudicate";
import { CLIENTS } from "./data";
import { Adjudication, Client, Coded, Cred } from "./types";

export interface Posted { claimId: string; adjudication: Adjudication; at: number }

export const claimId = (clientId: string, provider: string, date: string, segs: Coded[]): string =>
  createHash("sha256").update(JSON.stringify([clientId, provider, date, segs.map((s) => [s.start, s.end, s.code])])).digest("hex").slice(0, 12);

/** One book per session. Submitting is idempotent on the claim id; authorized units are consumed once. */
export class Ledger {
  clients: Client[] = structuredClone(CLIENTS);
  posted = new Map<string, Posted>();
  touched = Date.now();

  client(id: string): Client {
    const c = this.clients.find((x) => x.id === id);
    if (!c) throw new Error("unknown client");
    return c;
  }

  post(clientId: string, provider: string, cred: Cred, date: string, segs: Coded[]): { duplicate: boolean; posted: Posted } {
    const client = this.client(clientId);
    if (segs.some((s) => s.code === null)) throw new Error("every line needs a code before submitting");
    const id = claimId(clientId, provider, date, segs);
    const prior = this.posted.get(id);
    if (prior) return { duplicate: true, posted: prior };
    const adj = adjudicate(client, cred, segs);
    if (adj.overlaps.length) throw new Error("lines overlap in time; fix the note before submitting");
    for (const t of adj.totals) client.used[t.code] += t.authorized;
    const posted = { claimId: id, adjudication: adj, at: Date.now() };
    this.posted.set(id, posted);
    return { duplicate: false, posted };
  }
}
