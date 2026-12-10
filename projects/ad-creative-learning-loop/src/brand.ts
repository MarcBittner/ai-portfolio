export type ChannelId = "paid_social" | "short_video" | "email";
export type HookType = "problem" | "proof" | "offer" | "curiosity" | "how_to";

export interface Channel {
  id: ChannelId;
  name: string;
  limit: number;
  field: string;
  note: string;
  spendPerVariant: number;
  impressionsPerVariant: number;
}

export interface Asset {
  id: string;
  kind: "product_shot" | "ugc" | "founder" | "testimonial";
  label: string;
}

export const HOOKS: { id: HookType; label: string; desc: string }[] = [
  { id: "problem", label: "Problem", desc: "Names the annoyance the product removes" },
  { id: "proof", label: "Proof", desc: "Leads with a review, rating or customer quote" },
  { id: "offer", label: "Offer", desc: "Leads with price, bundle or guarantee" },
  { id: "curiosity", label: "Curiosity", desc: "Opens a question the viewer wants closed" },
  { id: "how_to", label: "How-to", desc: "Shows the product being used in one step" },
];

export const CHANNELS: Channel[] = [
  {
    id: "paid_social",
    name: "Paid social feed",
    limit: 125,
    field: "Primary text",
    note: "Scroll-stopping first line; people read the first few words only",
    spendPerVariant: 400,
    impressionsPerVariant: 40_000,
  },
  {
    id: "short_video",
    name: "Short video (organic)",
    limit: 70,
    field: "On-screen first line",
    note: "Line shown over the first two seconds; the clip matters as much as the words",
    spendPerVariant: 0,
    impressionsPerVariant: 25_000,
  },
  {
    id: "email",
    name: "Email subject line",
    limit: 50,
    field: "Subject",
    note: "Short, plain; offers and curiosity read differently in an inbox",
    spendPerVariant: 0,
    impressionsPerVariant: 12_000,
  },
];

export const BRAND = {
  name: "Shoreline Stick",
  oneLine: "A mineral sunscreen stick, SPF 30, made for people who hate sunscreen.",
  voice: ["Plain and dry, a little funny", "Second person, short sentences", "No exclamation marks"],
  facts: [
    "SPF 30, zinc oxide only",
    "Rubs in clear on most skin tones",
    "Water resistant for 80 minutes",
    "Fits in a pocket, 0.5 oz",
    "$18 each, 3 for $45",
    "30-day money-back guarantee",
    "4.7 stars from 2,300 reviews",
  ],
  proof: [
    "“First sunscreen my kid doesn’t run from.”",
    "“No white cast. I checked in the car mirror.”",
  ],
  banned: ["waterproof", "reef safe", "reef-safe", "cure", "prevents cancer", "dermatologist approved", "100%"],
  assets: [
    { id: "a1", kind: "product_shot", label: "Stick on wet sand, close up" },
    { id: "a2", kind: "ugc", label: "Parent applying it on a squirming kid at the beach" },
    { id: "a3", kind: "founder", label: "Founder explaining why zinc only" },
    { id: "a4", kind: "testimonial", label: "Review screenshot montage" },
  ] as Asset[],
};

export function channel(id: string): Channel {
  const c = CHANNELS.find((x) => x.id === id);
  if (!c) throw new Error(`unknown channel ${id}`);
  return c;
}

export function isHook(x: unknown): x is HookType {
  return typeof x === "string" && HOOKS.some((h) => h.id === x);
}

export function allowedNumbers(): Set<string> {
  const out = new Set<string>();
  for (const s of [...BRAND.facts, ...BRAND.proof]) for (const m of s.match(/\d[\d,.]*/g) ?? []) out.add(normNum(m));
  return out;
}

export function normNum(s: string): string {
  return s.replace(/,/g, "").replace(/\.$/, "");
}
