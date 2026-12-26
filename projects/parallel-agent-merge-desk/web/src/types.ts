export type Files = Record<string, string>;

/** One agent's work: the changed files in full, null for a deleted file, and the checks written for its ticket. */
export interface Branch {
  id: string;
  /** The branch in git, as the merge list names it. */
  ref?: string;
  name: string;
  ticket: string;
  files: Record<string, string | null>;
  checks: string;
  version: number;
}

export interface Workspace {
  base: Files;
  /** The team's own checks. They hold for each branch, and no agent may change them. */
  rules: string;
  /** Files a person must read before a change to them ships, and why. */
  read: Record<string, string>;
  branches: Branch[];
}

export interface Red { check: string; owner: string; why: string }
export interface Run { reds: Red[]; total: number }

export type Fault = { kind: "red"; reds: Red[] } | { kind: "proof"; checks: number };

export interface Clash { mask: number; reds: Red[] }

export interface Proof { red: number; all: number; /** False when the checks cannot even be loaded without the branch. */ starts: boolean }

export interface Survey {
  baseReds: Red[];
  /** Per branch, on its own: null when it may be considered at all. */
  faults: (Fault | null)[];
  /** Own checks that are red on the shared code without the branch. */
  proofs: Proof[];
  /** Red checks for each combination of branches that are fine alone. Index is the bit mask. */
  runs: Map<number, Run>;
  clashes: Clash[];
  /** All branches that are not red alone, in one merge. */
  together: Run;
  /** What a merge queue would land: it takes branches as they arrive and refuses the one that turns a check red. */
  queue: number;
  lines: number[];
}

export interface Plan {
  possible: boolean;
  mask: number;
  /** How many sets of the same size pass as well, this one included. */
  equal: number;
  read: number;
  order: number[] | null;
}

export interface Reply { files: Record<string, string>; checks?: string }
export type Verdict = { ok: true; branch: Branch } | { ok: false; reason: string; reds: Red[] };
