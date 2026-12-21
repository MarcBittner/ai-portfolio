import type { entities, run, transfers, view } from "./engine";
import type { read, status } from "../service";

export type Feat = number | null;
export type Feats = Record<string, Feat>;
export const MERGE = "merge", NO_MATCH = "no_match", REVIEW = "review";
export type PairDecision = typeof MERGE | typeof NO_MATCH | typeof REVIEW;

export interface Pair { a: string; b: string; feats: Feats; decision: PairDecision; rule: string; score: number }
export interface Proposal { verdict: string; fields: string[]; reason: string; tier: string; label: string }
export interface Gate { modes: Record<string, Record<string, number>>; proposer_accuracy: number }
export interface Listing { id: string; source: string; mask: Record<string, string> }

export interface BaseRec { id: string; source: string }
export interface Customer extends BaseRec { first: string; last: string; email: string; phone: string; dob: string; address: string }
export interface Athlete extends BaseRec {
  first: string; last: string; sport: string; position: string; cls: string; home_town: string; height: number;
  school: string; previous_school: string; date: string;
}

export type Kind = "customer" | "sports";

export interface SportsRow { raw: Omit<Athlete, "height"> & { height: string } }
export interface CustomerRow { raw: Customer; linker: LinkerView }

export type RunView = ReturnType<typeof run>;
export type TransferView = ReturnType<typeof transfers>[number];
export type EntityView = ReturnType<typeof entities>[number];
export type PairView = ReturnType<typeof view>;
export type EvalView = ReturnType<typeof read.eval>;
export type StatusView = ReturnType<typeof status>;

export interface Spec {
  kind: Kind;
  sources: readonly string[];
  priority: Record<string, number>;
  goldenFields: readonly string[];
  gate: Gate;
  system: string;
  fields: readonly string[];
  card(pair: Pair, x: Listing, y: Listing): string;
  agreeing(pair: Pair): string[];
  heuristic(pair: Pair): Proposal;
}

export interface World {
  spec: Spec;
  records: BaseRec[];
  raw: Map<string, BaseRec>;
  toks: Map<string, Listing>;
  linker: Map<string, LinkerView> | null;
  pairs: Map<string, Pair>;
  nCandidates: number;
  truth: Set<string>;
  trapOf: Map<string, string>;
  entityOf: Map<string, string>;
}

export interface LinkerView { email: string | null; phone: string | null; dob: string[]; name_bits: number; addr_bits: number }

export interface AuditEntry {
  t: string; pair: [string, string]; verdict: string; who: string; proposal: string; proposal_label: string; overrode_proposal: boolean;
}

export interface State { decisions: Map<string, string>; proposals: Map<string, Proposal>; audit: AuditEntry[] }

export const emptyState = (): State => ({ decisions: new Map(), proposals: new Map(), audit: [] });
