import { rpc } from "./db";
import { split } from "./engine/engine";
import type { AuditEntry, Kind, Proposal, State } from "./engine/types";
import type { Store } from "./store";

interface Stored {
  decisions: { a: string; b: string; verdict: string }[];
  proposals: { a: string; b: string; proposal: Proposal }[];
  audit: AuditEntry[];
}

export const supabaseStore: Store = {
  async load(kind: Kind): Promise<State> {
    const d = await rpc<Stored>("rs_state", { p_dataset: kind });
    return {
      decisions: new Map(d.decisions.map((x) => [`${x.a}|${x.b}`, x.verdict])),
      proposals: new Map(d.proposals.map((x) => [`${x.a}|${x.b}`, x.proposal])),
      audit: d.audit,
    };
  },
  async propose(kind, key, p) {
    const [a, b] = split(key);
    await rpc("rs_propose", { p_dataset: kind, p_a: a, p_b: b, p_proposal: p });
  },
  async decide(kind, key, verdict, entry) {
    const [a, b] = split(key);
    await rpc("rs_decide", { p_dataset: kind, p_a: a, p_b: b, p_verdict: verdict, p_entry: entry });
  },
  async reset(kind) {
    await rpc("rs_reset", { p_dataset: kind });
  },
};
