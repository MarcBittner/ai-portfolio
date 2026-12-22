import type { Agent, Listing } from "./shared.js";

export const AGENTS: Agent[] = [
  {
    id: "rosa", name: "Rosa Delgado", market: "Harbor Point",
    voice: "Warm and neighbourly. Short sentences. Talks about mornings and kitchens.",
    signoff: "Come sit on the porch with me, Rosa",
    phrases: ["front-porch", "come see"], never: ["luxury", "stunning", "must-see"],
    story: "Rosa has walked Harbor Point with her dog every morning for nine years.",
  },
  {
    id: "devon", name: "Devon Park", market: "Ridgeview",
    voice: "Calm and factual. Leads with light, layout and numbers. No exclamation marks.",
    signoff: "Questions welcome, Devon",
    phrases: ["natural light", "floor plan"], never: ["cozy", "dream home", "!"],
    story: "Devon drew floor plans for an architect for six years before selling homes.",
  },
  {
    id: "imani", name: "Imani Brooks", market: "Old Mill",
    voice: "Upbeat and local. Names the streets and the Saturday market.",
    signoff: "See you Saturday, Imani",
    phrases: ["Saturday market", "walk it with me"], never: ["charming", "gem", "won't last"],
    story: "Imani runs the flower stall at the Old Mill Saturday market.",
  },
];

export const LISTINGS: Listing[] = [
  { id: "alder", agentId: "rosa", address: "214 Alder Street", neighborhood: "Harbor Point", price: 685000, beds: 3, baths: 2, sqft: 1640, features: ["covered front porch", "1928 fir floors", "breakfast nook"], openHouse: "Sunday 1 to 3 pm" },
  { id: "kestrel", agentId: "devon", address: "88 Kestrel Court", neighborhood: "Ridgeview", price: 925000, beds: 4, baths: 3, sqft: 2380, features: ["south-facing living room", "main-floor office", "two-car garage"], openHouse: "Saturday 11 am to 1 pm" },
  { id: "millrace", agentId: "imani", address: "7 Millrace Lane", neighborhood: "Old Mill", price: 449000, beds: 2, baths: 1, sqft: 980, features: ["brick patio", "new roof in 2025", "bike shed"], openHouse: "Saturday 2 to 4 pm" },
];

export const IDEAS = [
  { title: "Let agents save a story per listing, not only per agent", evidence: "Agents say drafts sound generic when two listings read alike." },
  { title: "Learn phrases from the edits an agent makes", evidence: "Edited drafts often add the same closing line." },
  { title: "Schedule approved posts to social accounts", evidence: "Asked for on two discovery calls. No review data yet." },
];

// Invented review history, so the results screen has something to compare on first load.
export const HISTORY: Array<[version: "v1" | "v2", status: "approved" | "edited" | "rejected", reason: string, firstPass: boolean, count: number]> = [
  ["v1", "approved", "", true, 3], ["v1", "edited", "", true, 6], ["v1", "rejected", "Sounds generic", true, 7],
  ["v1", "rejected", "Does not sound like me", false, 4],
  ["v2", "approved", "", true, 11], ["v2", "edited", "", true, 5], ["v2", "rejected", "Sounds generic", true, 2],
  ["v2", "rejected", "Too long", false, 2],
];
