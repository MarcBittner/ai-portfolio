import { SHADES, type Shade, type Tone } from "./catalog";

export type Goal = "cover-gray" | "darker" | "lighter" | "refresh";
export type History = "none" | "box-dye" | "henna" | "bleach";

export interface Profile {
  level: number;
  gray: number;
  goal: Goal;
  tone: Tone;
  history: History;
  reaction: boolean;
}

export const DEFAULT_PROFILE: Profile = { level: 5, gray: 30, goal: "cover-gray", tone: "neutral", history: "none", reaction: false };

/** Why a person, not a web page, should choose the color. */
export function salonReason(p: Profile): string | null {
  if (p.reaction) return "You reacted to hair color before. Please do not color at home until a colorist has talked with you and you have done a patch test.";
  if (p.history === "henna") return "Henna can react badly with permanent color. A colorist needs to do a strand test first.";
  if (p.history === "bleach") return "Bleached hair takes color unevenly. A colorist can even it out safely.";
  if (p.goal === "lighter" && p.history === "box-dye") return "Color will not lift old box dye. A colorist can lighten it safely.";
  return null;
}

/** Levels the goal may move from the current one. Permanent color at home lifts two levels at most. */
function range(p: Profile): [number, number] {
  if (p.goal === "lighter") return [p.level + 1, p.level + 2];
  if (p.goal === "darker") return [p.level - 3, p.level - 1];
  return [p.level - 1, p.level + 1];
}

export interface Match {
  shade: Shade;
  why: string;
}

export function matchShades(p: Profile): Match[] {
  if (salonReason(p)) return [];
  const [low, high] = range(p);
  const target = p.goal === "lighter" ? p.level + 1 : p.goal === "darker" ? p.level - 1 : p.level;
  return SHADES.filter((s) => s.level >= low && s.level <= high && (p.gray < 50 || s.gray === "full"))
    .map((s) => ({ s, score: (s.tone === p.tone ? 0 : s.tone === "neutral" || p.tone === "neutral" ? 2 : 4) + Math.abs(s.level - target) + (s.family === "red" ? 1.5 : 0) }))
    .sort((a, b) => a.score - b.score || a.s.id.localeCompare(b.s.id))
    .slice(0, 3)
    .map(({ s }) => ({ shade: s, why: why(p, s) }));
}

function why(p: Profile, s: Shade): string {
  const step = s.level - p.level;
  const depth = step === 0 ? "same depth as your hair now" : `${Math.abs(step)} level${Math.abs(step) > 1 ? "s" : ""} ${step > 0 ? "lighter" : "darker"}`;
  const gray = p.gray === 0 ? "" : s.gray === "full" ? ", covers gray fully" : ", blends gray softly";
  return `${s.tone} tone, ${depth}${gray}`;
}
