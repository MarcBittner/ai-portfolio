import type { AuditEntry, Kind, Proposal, State } from "./engine/types";

export interface Store {
  load(kind: Kind): Promise<State>;
  propose(kind: Kind, key: string, p: Proposal): Promise<void>;
  decide(kind: Kind, key: string, verdict: string, entry: AuditEntry): Promise<void>;
  reset(kind: Kind): Promise<void>;
}
