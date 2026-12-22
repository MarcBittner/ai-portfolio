export const CHANNELS = {
  social: { label: "Social post", fields: { caption: "Caption", hashtags: "Hashtags" }, limits: { caption: 600, hashtags: 120 } },
  email: { label: "Lead nurture email", fields: { subject: "Subject", body: "Body" }, limits: { subject: 60, body: 900 } },
  ad: { label: "Search ad", fields: { headline: "Headline", description: "Description" }, limits: { headline: 30, description: 90 } },
  seo: { label: "Listing page SEO", fields: { title: "Page title", meta: "Meta description" }, limits: { title: 60, meta: 155 } },
} as const;

export type Channel = keyof typeof CHANNELS;
export type Copy = Record<string, string>;
export type Version = "v1" | "v2";

export const VERSIONS: Record<Version, string> = { v1: "v1: listing facts only", v2: "v2: listing facts + agent brand" };
export const REJECT_REASONS = ["Sounds generic", "Does not sound like me", "Wrong or missing fact", "Too long", "Not for this buyer"] as const;
export const IDEA_STATUSES = ["Undecided", "Build", "Needs research", "Park"] as const;

export interface Agent {
  id: string; name: string; market: string; voice: string; signoff: string;
  phrases: string[]; never: string[]; story: string;
}
export interface Listing {
  id: string; agentId: string; address: string; neighborhood: string; price: number; beds: number; baths: number;
  sqft: number; features: string[]; openHouse: string;
}
export interface Check { id: string; label: string; ok: boolean; detail: string }
export interface Step { name: string; detail: string }
export interface Draft {
  id: number; listingId: string; channel: Channel; version: Version; copy: Copy; checks: Check[]; steps: Step[];
  writer: string; status: "review" | "approved" | "edited" | "rejected"; reason: string; address: string; agent: string;
}
export interface Stat {
  version: Version; drafted: number; firstPass: number; asWritten: number; edited: number; rejected: number; waiting: number;
}
export interface Idea { id: number; title: string; evidence: string; status: (typeof IDEA_STATUSES)[number]; note: string }
