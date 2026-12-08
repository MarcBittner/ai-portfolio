export interface Rect { x: number; y: number; w: number; h: number }
export interface Room extends Rect { id: string; name: string; use: "business" | "assembly" | "storage" | "restroom" | "corridor" | "industrial"; turningIn?: number }
export interface Door { id: string; a: string; b: string; x: number; y: number; clearIn: number }
export interface Ramp { id: string; riseIn: number; runFt: number }
export interface Revision {
  id: string;
  label: string;
  lot: Rect;
  building: Rect;
  heightFt: number;
  rooms: Room[];
  doors: Door[];
  ramps: Ramp[];
}
export type Agent = "zoning" | "egress" | "accessibility";
export type Verdict = "pass" | "violation" | "judgment";
export interface Check { rule: string; element: string; measured: number; required: number; unit: string; op: "min" | "max"; verdict: Verdict }
export interface Finding extends Check {
  id: string;
  agent: Agent;
  clause: string;
  sheet: string;
  text: string;
  comment?: { text: string; source: "model" | "template"; tier: string; note: string };
}
