export type Canon =
  | "lot_id" | "chassis_id" | "title" | "year" | "make" | "model" | "trim"
  | "price" | "mileage" | "location" | "url";

export const CANON: Canon[] = [
  "lot_id", "chassis_id", "title", "year", "make", "model", "trim",
  "price", "mileage", "location", "url",
];

export type Transform = "identity" | "km_to_mi" | "gbp_to_usd" | "eur_to_usd";

export const ALLOWED_TRANSFORMS: Record<Canon, Transform[]> = {
  lot_id: ["identity"], chassis_id: ["identity"], title: ["identity"], year: ["identity"],
  make: ["identity"], model: ["identity"], trim: ["identity"], location: ["identity"], url: ["identity"],
  price: ["identity", "gbp_to_usd", "eur_to_usd"],
  mileage: ["identity", "km_to_mi"],
};

export interface FieldMap { path: string; transform: Transform }
export type Mapping = Partial<Record<Canon, FieldMap>>;
export type RawRecord = Record<string, unknown>;

export type FeedId = "auction-house-a" | "dealer-b" | "venue-c";

export interface Listing {
  feed: FeedId;
  lot_id: string;
  chassis_id: string;
  year: number;
  make: string;
  model: string;
  trim: string;
  price_usd: number;
  mileage_mi: number;
  location: string;
  url: string;
}

export interface Quarantined { index: number; reasons: string[] }

export type Evidence = "retained" | "name+shape" | "cross-feed" | "model";

export interface FieldProposal {
  target: Canon;
  from: FieldMap | null;
  to: FieldMap;
  evidence: Evidence;
  note: string;
  sample?: string;
}

export interface Proposal {
  id: string;
  feed: FeedId;
  status: "ready" | "needs_review" | "abstain";
  fields: FieldProposal[];
  unresolved: Canon[];
  mapping: Mapping;
  replay: { total: number; valid: number };
  model: { asked: boolean; tier: string; label: string; accepted: string[]; rejected: string[]; error?: string };
  reasons: string[];
  decided?: "approved" | "rejected";
}
