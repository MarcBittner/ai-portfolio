export type Kind = "title" | "refresh" | "merge" | "restore" | "citation" | "new" | "speed";
export type Team = "dev" | "content" | "seo";
export type Days = Record<Team, number>;

export interface QueryRow {
  query: string;
  page: string;
  clicks: number;
  impressions: number;
  position: number;
  prior: number | null;
}
export interface Feature { aio: boolean; cited: boolean }
export type Features = Record<string, Feature>;

export interface WorkRequest {
  id: string;
  title: string;
  from: string;
  kind: Kind;
  pages: string[];
  wording: string;
  sells: boolean;
  days: Days;
  /** Only for a new page: the searches it should answer, with monthly volume. */
  terms: { query: string; searches: number }[];
  pinned: boolean;
}

export interface Settings {
  brandTerms: string[];
  shopHost: string;
  articleVisit: number;
  shopConversion: number;
  orderValue: number;
  speedLift: number;
  smallValue: number;
  capacity: Days;
  aioUncited: number;
  aioCited: number;
  /** Normal click rate at positions 1 to 10, as a share. */
  topRates: number[];
}

export interface Learned { change: string; kind: Kind; ratio: number }

export interface Desk {
  rows: QueryRow[];
  features: Features;
  requests: WorkRequest[];
  settings: Settings;
  learned: Learned[];
}
