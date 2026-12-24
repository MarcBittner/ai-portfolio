export type SeatName = "harness" | "payload";
export type Value = number | string | null | number[];

export interface Node {
  id: string; label: string; kind: "battery" | "panel" | "splice" | "load"; pos: [number, number];
  power?: number; min_v?: number; emf?: number;
}
export interface Wire {
  id: string; label: string; a: string; b: string; awg: number; length: number; fuse: number | null; bundle: string | null;
}
export interface Doc { nodes: Record<string, Node>; wires: Record<string, Wire>; next: number }

export interface Finding { key: string; rule: string; target: string; label: string; limit: number | null; text: string }
export interface Solved {
  ok: boolean; findings: Finding[]; grams: number;
  nodes: Record<string, { volts: number }>;
  wires: Record<string, { amps: number; temp: number; ampacity: number; grams: number }>;
}
export interface Held {
  id: string; seat: SeatName; other: SeatName; kind: "value" | "gone" | "delete"; label: string;
  current: Value; mine_text: string; current_text: string;
}
export interface Row {
  key: string; label: string; rule: string; limit: number | null; text: string;
  mine: number | null; theirs: number | null; merged: number | null;
}
export interface Report {
  status: "clash" | "merged"; rev: number; base: number; rows: Row[]; seat: SeatName; other: SeatName; held: number;
  mine: string[]; theirs: string[];
}
export interface RoomState {
  epoch: string; rev: number; doc: Doc; solved: Solved; held: Held[]; report: Report | null;
  log: { rev: number; seat: SeatName; text: string }[];
  released: { rev: number; seat: SeatName } | null;
  peers: { seat: SeatName; selected: string | null }[];
}

export type Edit =
  | { kind: "set"; target: "wire" | "node"; key: string; field: string; value: Value }
  | { kind: "remove"; key: string }
  | { kind: "add"; wire: Omit<Wire, "label"> };
export type Op = Edit & { id: string; base: number };

export interface Fix { id: string; by: "model" | "rules"; title: string; grams: number; result: string }
export interface Proposal { rev: number; source: string; note: string; tested: number; options: Fix[] }
