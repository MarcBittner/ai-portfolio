import type { Store } from "../lib/store";
import type { Kind, State } from "../lib/engine/types";

// Same cap as rs_decide in supabase/migrations.
const AUDIT_CAP = 500;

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
      if (s.audit.length >= AUDIT_CAP) throw new Error("the audit log is full, reset to continue");
      s.decisions.set(key, verdict);
      s.audit.push(entry);
    },
    async reset(k) { all.delete(k); },
  };
}
