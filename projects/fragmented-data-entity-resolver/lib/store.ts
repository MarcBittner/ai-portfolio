import type { AuditEntry, Kind, Proposal, State } from "./engine/types";

export interface Store {
  load(kind: Kind): Promise<State>;
  propose(kind: Kind, key: string, p: Proposal): Promise<void>;
  decide(kind: Kind, key: string, verdict: string, entry: AuditEntry): Promise<void>;
  reset(kind: Kind): Promise<void>;
}

export const AUDIT_CAP = 500;

export function memoryStore(): Store {
  const all = new Map<Kind, State>();
  const get = (k: Kind) => {
    if (!all.has(k)) all.set(k, { decisions: new Map(), proposals: new Map(), audit: [] });
    return all.get(k)!;
  };
  return {
    async load(k) {
      const s = get(k);
      return { decisions: new Map(s.decisions), proposals: new Map(s.proposals), audit: [...s.audit] };
    },
    async propose(k, key, p) { get(k).proposals.set(key, p); },
    async decide(k, key, verdict, entry) {
      const s = get(k);
      if (s.audit.length >= AUDIT_CAP) throw new Error("audit log is full, reset to continue");
      s.decisions.set(key, verdict);
      s.audit.push(entry);
    },
    async reset(k) { all.delete(k); },
  };
}
