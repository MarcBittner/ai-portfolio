import type { Finding, MovedRef, Para, Status } from "./engine/types";

/** What the browser receives. */
export interface ClauseView {
  id: string;
  depth: number;
  number: string;
  heading: string;
  text: string;
}
export interface RedlineView {
  id: string;
  title: string;
  instruction: string;
  draftedBy: string;
  draftedOn: number;
  state: "pending" | "landed" | "dismissed";
  landedVersion: number | null;
  verdict: VerdictView | null;
}
export interface VerdictView {
  status: Status;
  findings: (Finding & { since?: string })[];
  moved: MovedRef[];
  followed: { number: string; before: string; after: string }[];
  /** Only the clauses that landing would change. */
  preview: Para[];
  /** Clauses whose wording the reader may rewrite before landing. */
  editable: { id: string; number: string; text: string }[];
}
export interface View {
  title: string;
  version: number;
  modelConnected: boolean;
  clauses: ClauseView[];
  sinceFirst: Para[];
  redlines: RedlineView[];
  versions: { number: number; author: string; note: string; kind: string }[];
  events: { id: string; at: string; actor: string; text: string }[];
  canUndo: boolean;
}
