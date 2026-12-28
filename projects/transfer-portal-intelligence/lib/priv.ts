import type { AthleteCard } from "./queries";

/** Private facts. They exist for invented players only: every function takes an invented id and throws on a real one. */
export interface Priv {
  gpa: number; credits: number; major: string; injury: { text: string; since: string } | null; agency: string | null; agentName: string | null;
  wants: string[]; film: { title: string; season: string; shown: boolean }[]; pay: number; guardian: string;
}
export const TIERS = ["Starter, all-league level", "Starter", "Rotation", "Depth"] as const;
export type Tier = (typeof TIERS)[number];

function rnd(seed: string) {
  let h = 2166136261;
  for (const ch of seed) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return () => {
    h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  };
}
const MAJORS = ["Kinesiology", "Business", "Communication", "Sociology", "Computer science", "Criminal justice", "Marketing", "Biology", "Education", "Economics"];
const AGENTS = ["Dana Whitlow", "Marcus Teel", "Priya Anand", "Joel Farrow", "Renee Castellan", "Omar Haddix", "Kate Lindgren", "Theo Marsh"];
const WANTS = ["Playing time", "Close to home", "A degree he can finish", "A staff he knows", "A winning team", "Full scholarship"];
const INJURY = ["Ankle sprain, back at practice", "Shoulder repaired, cleared", "Hamstring, two games missed", "Knee, full season missed, cleared in August"];
/** Middle of the invented yearly range, in thousands of dollars, for a starter. */
export const PAY_BASE: Record<string, number> = { QB: 620, RB: 190, WR: 290, TE: 170, OL: 260, DL: 300, LB: 180, CB: 230, S: 170, PG: 520, SG: 430, SF: 400, PF: 420, C: 460 };
const TIER_X: Record<Tier, number> = { "Starter, all-league level": 1.9, Starter: 1, Rotation: 0.42, Depth: 0.14 };

export function tierOf(a: Pick<AthleteCard, "prod">): Tier {
  return a.prod === "Elite" ? TIERS[0] : a.prod === "High" ? TIERS[1] : a.prod === "Solid" ? TIERS[2] : TIERS[3];
}
export function priv(a: AthleteCard): Priv {
  if (/:/.test(a.id)) throw new Error("private facts were asked for a real player");
  const r = rnd(a.id);
  const pick = <T,>(xs: readonly T[]) => xs[Math.floor(r() * xs.length)];
  const base = PAY_BASE[a.position] ?? 150;
  const pay = Math.max(10, Math.round((base * TIER_X[tierOf(a)] * (0.78 + r() * 0.5)) / 10) * 10);
  const gpa = Math.round((2.3 + r() * 1.7) * 100) / 100;
  const yrs = a.cls === "FR" ? 0 : a.cls === "SO" ? 1 : a.cls === "JR" ? 2 : 3;
  const hoops = a.sport === "Basketball";
  const wants = [...WANTS].sort(() => r() - 0.5).slice(0, 2);
  return {
    gpa, credits: 14 + yrs * 30 + Math.floor(r() * 12), major: pick(MAJORS), injury: r() < 0.28 ? { text: pick(INJURY), since: r() < 0.5 ? "2026-10-11" : "2026-09-20" } : null,
    agency: a.agent, agentName: a.agent ? pick(AGENTS) : null, wants,
    film: [{ title: "Season highlights", season: "2026", shown: true }, { title: hoops ? "Last five minutes" : "Third downs", season: "2026", shown: true }, { title: hoops ? "Summer scrimmage" : "Spring game", season: "2026", shown: false }],
    pay, guardian: "Mother",
  };
}
/** The invented people of the story. The player portal belongs to one of them in each sport. */
export const HERO = { football: "a0121", basketball: "a0128" } as { football: string; basketball: string };
/** The program whose general manager you are, and the agency you work for. */
export const GM_SCHOOL = "s1";
export const MY_AGENCY = "Brightwater Group";
/** A sum that does not end on ten thousand gets a third decimal, so the figures on a page always add up. */
export const usd = (thousands: number) => (thousands >= 1000 ? `$${(thousands / 1000).toFixed(thousands >= 10000 ? 1 : thousands % 10 ? 3 : 2)}M` : `$${Math.round(thousands)}K`);
