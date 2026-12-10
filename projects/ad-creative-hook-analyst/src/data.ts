import type { Hook } from "./taxonomy.ts";

export interface Ad {
  id: string;
  platform: "Meta" | "TikTok" | "YouTube" | "LinkedIn";
  line: string;
  spend: number;
  impressions: number;
  views3s: number;
  clicks: number;
  purchases: number;
  revenue: number;
}

// Opening lines for a fictional electrolyte drink. The planted hook is used only to shape the
// synthetic metrics; the analyst never reads it and tags each line itself.
const LINES: Record<Hook, string[]> = {
  problem: [
    "Tired of crashing at 3pm no matter how much coffee you drink?",
    "I used to wake up with a headache after every long run.",
    "Your water bottle is not the problem. What's missing from it is.",
    "Still cramping halfway through your workout?",
    "Struggling to stay focused through back-to-back meetings?",
    "Sick of sports drinks that taste like melted candy?",
    "That afternoon fog? It's probably not about sleep.",
    "I hate how sluggish I feel after a flight.",
  ],
  question: [
    "How much salt do you actually lose in a hot yoga class?",
    "What happens if you only drink plain water all day?",
    "Why do marathon runners carry packets in their socks?",
    "Which of these three drinks would a dietitian pick?",
    "Do you know what is in your sports drink?",
    "Can one packet replace your second coffee?",
    "Is eight glasses a day actually enough?",
  ],
  social_proof: [
    "40,000 nurses keep this in their scrub pocket.",
    "My whole run club switched and nobody told me why.",
    "\"I didn't expect to reorder this three times.\" Verified review.",
    "Rated 4.8 stars by people who hate supplements.",
    "Why 12,000 cyclists voted this their ride drink.",
    "Everyone at my gym is suddenly carrying these.",
    "Over a million packets shipped to people who were skeptical.",
  ],
  demo: [
    "Watch this packet dissolve in four seconds.",
    "Here's what 16 ounces and one stick looks like.",
    "Pour, shake, done. Let me show you.",
    "Side by side: our mix and a bottled sports drink.",
    "Watch me test it on the hottest day of July.",
    "Here's how I pack a week of these in one pocket.",
    "Unboxing the variety pack so you can see every flavor.",
  ],
  offer: [
    "Get 30% off your first box this week only.",
    "Buy two boxes, the third is free.",
    "Free shipping ends Sunday night.",
    "Your first variety pack is $9. Today only.",
    "Use code SUMMER for 25% off.",
    "Subscribe and save $12 a month.",
    "Last chance: the bundle deal closes at midnight.",
  ],
  founder_story: [
    "I started this company in my kitchen after fainting on a hike.",
    "When we founded this, three stores told us no.",
  ],
};

const BASE: Record<Hook, { hookRate: number; ctr: number; cvr: number; aov: number; cpm: number; spend: number }> = {
  problem: { hookRate: 0.34, ctr: 0.014, cvr: 0.032, aov: 38, cpm: 9, spend: 4200 },
  question: { hookRate: 0.29, ctr: 0.011, cvr: 0.026, aov: 36, cpm: 9, spend: 2600 },
  social_proof: { hookRate: 0.26, ctr: 0.012, cvr: 0.033, aov: 39, cpm: 10, spend: 3100 },
  demo: { hookRate: 0.25, ctr: 0.01, cvr: 0.026, aov: 37, cpm: 10, spend: 2400 },
  offer: { hookRate: 0.18, ctr: 0.017, cvr: 0.024, aov: 27, cpm: 12, spend: 3600 },
  founder_story: { hookRate: 0.37, ctr: 0.013, cvr: 0.04, aov: 41, cpm: 9, spend: 450 },
};

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function generateAds(seed = 11): Ad[] {
  const rand = rng(seed);
  const jitter = (spread: number) => 1 + (rand() - 0.5) * 2 * spread;
  const platforms = ["Meta", "TikTok", "YouTube", "LinkedIn"] as const;
  const ads: Ad[] = [];
  for (const [hook, lines] of Object.entries(LINES) as [Hook, string[]][]) {
    const b = BASE[hook];
    for (const line of lines) {
      const spend = Math.round(b.spend * jitter(0.45));
      const impressions = Math.round((spend / (b.cpm * jitter(0.15))) * 1000);
      const quality = jitter(0.22);
      const clicks = Math.round(impressions * b.ctr * quality);
      const purchases = Math.round(clicks * b.cvr * jitter(0.18));
      ads.push({
        id: `AD-${String(ads.length + 101)}`,
        platform: platforms[ads.length % platforms.length]!,
        line,
        spend,
        impressions,
        views3s: Math.round(impressions * b.hookRate * quality),
        clicks,
        purchases,
        revenue: Math.round(purchases * b.aov * jitter(0.08)),
      });
    }
  }
  return ads;
}
