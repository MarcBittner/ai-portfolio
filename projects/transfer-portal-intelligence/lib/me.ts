/** The invented player's own settings and what each viewer gets from them. Everything here is invented. */
import { day as nice, type By } from "@/components/kit/fact";
import { roster } from "./agency";
import { dayDate, statText } from "./domain";
import { HERO, MY_AGENCY, priv } from "./priv";
import { athleteCard, inches, type AthleteCard } from "./queries";
import { read, type Claim, type Flag, type Me } from "./store";
import type { Ctx } from "./ui";

export type Film = Me["film"][number] & { url?: string };
export type MeX = Omit<Me, "film"> & { film: Film[]; askAnswer?: "yes" | "no"; askDay?: number };

export const on = (d: number) => nice(dayDate(d));
/** The day the school has to list him: two business days after the notice. */
export function listedBy(d: number) {
  let n = d, left = 2;
  while (left > 0) { n++; const w = new Date(`${dayDate(n)}T12:00:00Z`).getUTCDay(); if (w !== 0 && w !== 6) left--; }
  return n;
}
export function meOf(saved: Me | undefined, a: AthleteCard): MeX {
  const p = priv(a);
  return { claimed: false, enteringSoon: false, entered: false, story: {}, film: p.film, academics: "asked", hiddenFrom: [], wants: p.wants, ...(saved as Partial<MeX> | undefined) };
}
export function claimOf(claims: Record<string, Claim>, a: AthleteCard): Claim | null {
  if (claims[a.id]) return claims[a.id];
  if (a.id === HERO.football || a.id === HERO.basketball) return { agency: MY_AGENCY, agencyDay: 1 };
  return a.agent ? { agency: a.agent } : null;
}
/** Who speaks for him, for any invented player: what was saved, else what the agency's list started with, else the portal feed. */
export async function claimFor(c: Ctx, a: AthleteCard): Promise<Claim | null> {
  const { claims } = await roster({ ...c, sport: a.sport === "Basketball" ? "basketball" : "football" });
  return claimOf(claims, a);
}
/** The newest corrected value of each field. */
export function fixes(flags: Flag[], id: string): Record<string, { to: string; day: number }> {
  const out: Record<string, { to: string; day: number }> = {};
  for (const f of flags) {
    if (f.athleteId !== id || f.status !== "fixed") continue;
    const k = f.field.toLowerCase().replace(/ /g, "_");
    out[k] ??= { to: k === "weight" && /^\d+$/.test(f.to) ? `${f.to} lb` : f.to, day: f.answeredDay ?? f.day };
  }
  return out;
}
export const CHECKED = "From the player, checked with the school";

export async function hero(c: Ctx) {
  const id = HERO[c.sport];
  const [a, mine, flags, claims] = await Promise.all([athleteCard(c.vid, c.day, id), read("me"), read("flags"), read("claims")]);
  if (!a) throw new Error("the invented player is not in the data");
  return { id, a, name: `${a.first} ${a.last}`, me: meOf(mine[id], a), flags: flags.items, claim: claimOf(claims, a) };
}

export interface Row { key: string; label: string; value: string | null; by: By; who?: string }
export const CLASS_NAME: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };

export const POSITION: Record<string, string> = { QB: "Quarterback", RB: "Running back", WR: "Wide receiver", TE: "Tight end", OL: "Offensive line", DL: "Defensive line", LB: "Linebacker", CB: "Cornerback", S: "Safety", PG: "Point guard", SG: "Shooting guard", SF: "Small forward", PF: "Power forward", C: "Center" };

export function classLine(a: AthleteCard) {
  const p = priv(a);
  return `${p.major}, ${p.credits} credits, ${p.gpa.toFixed(2)} grade average`;
}
export function publicRows(a: AthleteCard, flags: Flag[]): Row[] {
  const fx = fixes(flags, a.id);
  const row = (key: string, label: string, value: string, by: By = "school", who?: string): Row =>
    fx[key] ? { key, label, value: fx[key].to, by: "player", who: `${CHECKED}, ${on(fx[key].day)}` } : { key, label, value, by, who };
  return [
    row("position", "Position", POSITION[a.position] ?? a.position), row("class", "Class", CLASS_NAME[a.cls] ?? a.cls), row("height", "Height", inches(a.height)), row("weight", "Weight", `${a.weight} lb`),
    row("school", "School", a.cur_name ?? "Unknown"), row("home_town", "Home town", a.home_town), row("stat", "Last season", statText(a.stat_value, a.stat_label)),
  ];
}

export type Who = "other" | "school";
/** The one place that decides who gets what. A row with no value is not shown to that viewer. */
export function viewOf(who: Who, a: AthleteCard, me: MeX, claim: Claim | null, flags: Flag[]): Row[] {
  const p = priv(a), out = me.entered;
  // His own school keeps yesterday's page until he enters, whatever he sets.
  const theirs = who === "other" || out;
  const shown = me.film.filter((f) => f.shown);
  const row = (key: string, label: string, value: string | null | false | undefined, by: By = "player", w?: string): Row => ({ key, label, value: value || null, by, who: w });
  const classes = who === "school" ? classLine(a) : me.academics === "programs" ? classLine(a) : me.academics === "asked" && me.askAnswer === "yes" && out ? classLine(a) : me.academics === "asked" && out ? "Shared if a program asks and you say yes" : null;
  return [
    ...publicRows(a, flags),
    row("claimed", "Page claimed by him", theirs && me.claimed && "Yes"),
    row("film", "Film", theirs && me.claimed && shown.length ? shown.map((f, i) => (i ? f.title.replace(/^[A-Z](?=[a-z])/, (x) => x.toLowerCase()) : f.title)).join(", ") : null),
    row("coach", "What a coach should know", theirs && me.claimed && me.story.coach),
    row("why", "Why he is moving on", theirs && out && me.story.why),
    row("looking", "What he is looking for", theirs && out && [me.story.looking, me.claimed && me.wants.join(", ")].filter(Boolean).join(". ")),
    row("agent", "Agent", theirs && claim?.answer === "confirmed" && `${claim.agency}, confirmed by him`),
    row("classes", "Classes", classes, who === "school" ? "school" : "player", who === "school" ? "From the school's own records" : undefined),
    row("health", "Health", who === "school" ? p.injury?.text ?? "Nothing reported" : null, "school", "From the school's own records"),
    row("entered", "In the portal", out && `Since ${on(me.enteredDay ?? 1)}`, "school"),
  ];
}
/** What the school saw before he touched anything. */
export const yesterday = (a: AthleteCard, me: MeX, flags: Flag[]) => viewOf("school", a, meOf(undefined, { ...a }), null, flags).map((r) => (r.key === "classes" ? { ...r, value: classLine(a) } : r));

/** Seven lines that can differ between two viewers, in the player's own words. */
export function sideRows(view: Row[]): { key: string; label: string; value: string | null }[] {
  const v = (k: string) => view.find((r) => r.key === k)?.value ?? null;
  const words = [v("coach"), v("why"), v("looking")].filter(Boolean).join(" ");
  return [
    { key: "entered", label: "That you are leaving", value: v("entered") }, { key: "claimed", label: "That you claimed this page", value: v("claimed") },
    { key: "film", label: "Your film", value: v("film") }, { key: "words", label: "Your own words", value: words || null }, { key: "agent", label: "Your agent", value: v("agent")?.replace(", confirmed by him", "") ?? null },
    { key: "classes", label: "Your classes", value: v("classes") }, { key: "health", label: "Your health", value: v("health") },
  ];
}

/** Invented counts, the same for the same player and day. */
export function num(seed: string, lo: number, hi: number) {
  let h = 2166136261;
  for (const ch of seed) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  h = Math.imul(h ^ (h >>> 15), 2246822507); h ^= h >>> 13;
  return lo + ((h >>> 0) % (hi - lo + 1));
}
export const LEVEL_NAMES = { football: ["Power Four", "Group of Six", "FCS"], basketball: ["High major", "Mid major", "Low major"] } as const;
/** A level inside a sentence: "the Power Four", "high major programs". */
export const levelIn = (label: string) => (/major$/.test(label) ? `${label.toLowerCase()} programs` : `the ${label}`);
/** The programs that looked at his page in one week, by level. The same list answers "who looked" and "who was told of a fix". */
export const lookers = (id: string, sport: "football" | "basketball", d: number) => LEVEL_NAMES[sport].map((label, i) => {
  const week = Math.floor((d - 1) / 7), looked = num(`${id}views${week}${i}`, 1, 9);
  return { label, looked, saved: Math.min(looked, num(`${id}saves${week}${i}`, 0, 3)) };
});
