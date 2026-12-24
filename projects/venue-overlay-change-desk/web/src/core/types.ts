export const KINDS = ["field", "stand", "wheelchair", "camera", "tent", "structure", "vehicle", "generator", "building", "lane", "gate"] as const;
export type Kind = (typeof KINDS)[number];

export const USES = ["hospitality", "standing", "office", "kitchen", "storage"] as const;
export type Use = (typeof USES)[number] | "";

/** A rectangle on the plan, in feet. x runs east and y runs south from the north-west corner. */
export interface Item {
  id: string;
  name: string;
  kind: Kind;
  use: Use;
  x: number;
  y: number;
  w: number;
  d: number;
  h: number;
}

export const PRIORITIES = ["Must", "Should", "Could"] as const;
export type Priority = (typeof PRIORITIES)[number];

export type Op =
  | { action: "add"; item: Item }
  | { action: "change"; id: string; to: Partial<Omit<Item, "id" | "kind">> }
  | { action: "remove"; id: string };

export interface Request {
  id: string;
  from: string;
  title: string;
  priority: Priority;
  ops: Op[];
  /** The ops as the department asked for them, kept once somebody has altered them. */
  asked?: Op[];
}

export interface Reviewer {
  id: string;
  name: string;
  stage: "internal" | "outside";
  days: number;
  watches: FactGroup[];
}

export type FactGroup = "views" | "wheelchair" | "broadcast" | "hospitality" | "gates" | "load" | "field" | "fire" | "structures";

export interface Brief {
  siteW: number;
  siteD: number;
  statusDate: string;
  freezeDate: string;
  drawingDays: number;
  contingency: number;
  seatsOnSale: number;
  paraSeatsOnSale: number;
  paraWheelchairPct: number;
  laneClear: number;
  tentGap: number;
  tentGroupMax: number;
  gateInchPerPerson: number;
  approachDepth: number;
  moveFee: number;
  creditPct: number;
  rates: Record<RateKey, number>;
}

export const RATE_KEYS = ["stand", "wheelchair", "camera", "tent", "structure", "vehicle", "generator", "gate"] as const;
export type RateKey = (typeof RATE_KEYS)[number];

export interface Project {
  venue: string;
  revision: number;
  brief: Brief;
  plan: Item[];
  requests: Request[];
  reviewers: Reviewer[];
}

export interface Rect { x: number; y: number; w: number; d: number }

export type CheckId = "fits" | "lane" | "tents" | "exits" | "budget" | "seats" | "wheelchair" | "reviews";

export interface Check {
  id: CheckId;
  label: string;
  ok: boolean;
  value: string;
  limit: string;
  /** One sentence per problem, or the margin when the check passes. */
  notes: string[];
  marks: { rect: Rect; text: string }[];
}
