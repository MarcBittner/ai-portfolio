export type Priority = "must" | "should" | "could";
export type Artefact = { name: string; text: string };
export type Change = {
  id: string; title: string; team: string; pipeline: string; run: string; cluster: string; priority: Priority;
  minutes: number; undo_minutes: number; state: string; artefacts: Artefact[];
};
export type Cluster = { name: string; cloud: "Azure" | "AWS"; version: string; live: string };
export type Window = { start: string; minutes: number; engineers: number; keep_way_back: boolean };
export type Space = { window: Window; clusters: Cluster[]; changes: Change[] };

export type Evidence = { source: string; file: string; line: number; text: string };
export type Finding = {
  rule: string; title: string; detail: string; fix: string; level: "break" | "warn"; evidence: Evidence[]; others: string[];
};
export type Step = {
  id: string; start: number; end: number; safe_until: number; one_way: string[]; findings: Finding[];
  after?: { id: string; why: string }[];
};
export type Held = {
  id: string; reasons: { place: string; hits: string; finding: Finding }[]; next: { clear: boolean; text: string };
};
export type Answer = { queue: Step[]; queue_breaks: number; plan: { go: Step[]; hold: Held[] } };
export type Recovery = {
  possible: boolean; why: string; evidence: Evidence[]; undo: { id: string; start: number; end: number; why: string }[];
  applied: string[]; clock: number; others: { id: string; way_back: boolean }[];
};
