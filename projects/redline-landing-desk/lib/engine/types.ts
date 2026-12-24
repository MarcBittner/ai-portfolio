/**
 * Clause text is stored "bound": a cross-reference holds the id of the clause it means (⟦id⟧),
 * never its number. Numbers exist only when text is rendered for one version of the contract.
 */
export interface Clause {
  id: string;
  /** 0 = unnumbered (title, parties), 1 = "4", 2 = "4.2", ... */
  depth: number;
  heading: string;
  text: string;
}
export type Doc = Clause[];

/** What a drafter (model, rule or person) hands in: plain words and clause numbers. */
export type DraftOp =
  | { kind: "replace"; clause: string; find: string; replace: string }
  | { kind: "delete"; clause: string }
  | { kind: "insert"; after: string; heading: string; text: string };

/** The same edit tied to clause ids, with the version it was written against. Text is bound. */
export type Op =
  | { kind: "rewrite"; base: number; clauseId: string; text: string }
  | { kind: "delete"; base: number; clauseId: string }
  | { kind: "insert"; base: number; afterId: string; newId: string; heading: string; text: string }
  | { kind: "misquote"; base: number; clauseId: string; find: string; replace: string; hits: number };

export type Level = "block" | "conflict" | "confirm";

export type Fix =
  | { kind: "repoint"; clauseId: string; fromId: string }
  | { kind: "term"; clauseId: string; phrase: string; suggestion: string }
  | { kind: "figure"; op: number; added: string; removed: string }
  | { kind: "requote"; op: number; wording: string }
  | { kind: "take"; op: number };

export interface Finding {
  /** Built from the content it describes, so an old confirmation cannot cover a new situation. */
  key: string;
  level: Level;
  kind: "quote" | "gone" | "reference" | "term" | "figure" | "sentence" | "conflict" | "definition" | "mismatch" | "place" | "duty" | "empty";
  title: string;
  detail: string;
  clauseId?: string;
  versions?: { drafted: string; now: string; redline: string }[];
  fix?: Fix;
}

export interface MovedRef {
  drafted: string;
  now: string;
  means: string;
  /** What a reader would find today under the number the redline was drafted with. */
  wouldHit: string | null;
}

export type Status = "ready" | "confirm" | "conflict" | "blocked" | "done";

export interface Seg {
  t: "same" | "ins" | "del";
  s: string;
}
export interface Para {
  id: string;
  prevId: string | null;
  depth: number;
  number: string;
  oldNumber: string;
  heading: string;
  state: "same" | "changed" | "added" | "deleted";
  segs: Seg[];
}

export interface Verdict {
  status: Status;
  findings: Finding[];
  moved: MovedRef[];
  /** References in other clauses that follow a clause to its new number. */
  followed: { number: string; before: string; after: string }[];
  /** Fixed: the wording after landing. For a conflict: the wording if the redline wins. */
  after: Doc;
  /** Last known numbers of clauses the current version no longer has. */
  lost: Map<string, string>;
}
