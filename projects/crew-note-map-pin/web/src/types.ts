import type { FeatureCollection } from "geojson";

export type Fix = { lon: number; lat: number; accuracy: number; age: number };
export type Settings = { gap: number; distance_pct: number; standoff: number; words_first: boolean };
export type Anchor = { name: string; ids: string[]; line: string | null; phone: boolean };
export type Clause = {
  kind: "phone" | "distance" | "direction" | "road" | "bank" | "near" | "ordinal" | "marker" | "type";
  quote: string; source: "both" | "rules" | "model" | "phone"; metres: number | null; way: string | null;
  anchor: Anchor | null; line: string | null; side: string | null; n: number | null; ids?: string[]; word: string | null;
};
export type Reading = {
  status: string; clauses: Clause[]; ignored: string[]; reader: "rules" | "model"; label: string; why: string;
};
export type Fact = Clause & {
  number: number; useless: boolean; dropped: boolean; fits: string[]; slack: number | null; allowed: number | null;
};
export type Answer = { key: string; value: string | null };
export type Areas = {
  cols: number; rows: number; west: number; south: number; east: number; north: number; masks: (string | null)[];
};
export type Decision = {
  state: "placed" | "ask" | "conflict" | "none"; asset: string | null; reason: string;
  question: { key: string; text: string; options: { value: string; label: string; assets: string[] }[] } | null;
  relax: { clauses: number[]; assets: string[]; ask: string }[]; could: string[]; clauses: Fact[];
  rivals: { id: string; worst: number | null; misses: number[] }[];
  nearest: { id: string; metres: number } | null; areas?: Areas;
};
export type Note = { id: string; text: string; fix: Fix | null; own?: boolean };
export type Work = { answers: Answer[]; dropped: number[] };
export type TestNote = { id: number | string; text: string; fix: Fix | null; meant: string };
export type Row = {
  key: string; name: string; why: string; settings: Settings; right: number; wrong: number; asked: number;
  verdict: string; reason: string; results: { id: number | string; result: "right" | "wrong" | "asked"; asset: string | null }[];
};
export type Trial = { rows: Row[]; total: number; by_model: number; nearest: { with_phone: number; wrong: number } };
export type Start = { network: FeatureCollection; model: boolean; notes: Note[]; trial_notes: TestNote[]; settings: Settings };
