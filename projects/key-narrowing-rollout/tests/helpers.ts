import { MemStore } from "../src/platform/memstore.ts";
import { everything, type Grant } from "../src/grants.ts";
import { handleCall, type Credential } from "../src/gateway/handle.ts";
import { seedPlatform } from "../src/callers/company.ts";

export const memory = () => { const s = new MemStore(); seedPlatform(s, "t"); return s; };
export const credential = (grants: Grant[] = everything, extra: Partial<Credential> = {}): Credential => ({
  org: "t", keyId: "t.k", keyName: "k", grants, epoch: 1, state: "everything", shadow: null, via: "key", ...extra,
});
export const one = (action: string, ...resources: string[]): Grant => ({ action, kind: resources.length > 1 ? "list" : "one", resources });
export const call = (store: MemStore, cred: Credential, query: string, variables: Record<string, unknown> = {}) =>
  handleCall({ credential: cred, query, variables, agent: "test", now: Date.parse("2026-12-01T00:00:00Z"), listAgeMs: 0 }, store);
