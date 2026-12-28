/** The general manager's side. Every player, figure and program here is invented. */
import { rpc, rows } from "./db";
import { CLASS_YEARS, CONFERENCES, dayDate, POSITIONS, SCHOOLS } from "./domain";
import { WINDOWS } from "./law";
import { GM_SCHOOL, priv, tierOf, type Tier } from "./priv";
import type { AthleteCard, FeedEvent } from "./queries";
import { read, write } from "./store";
import { sampleSport, type Ctx, type SportKey } from "./ui";

export const SCHOOL = SCHOOLS.find((s) => s.id === GM_SCHOOL)!;
export const CONFERENCE = CONFERENCES.find((c) => c.id === SCHOOL.conf)?.name ?? "";
/** Yearly budget for player pay, in thousands. */
export const BUDGET: Record<SportKey, number> = { football: 7000, basketball: 3600 };
export const PLAN_KEYS = ["A", "B", "C"] as const;
export type PlanKey = (typeof PLAN_KEYS)[number];
export const planKey = (v: unknown): PlanKey => (PLAN_KEYS.includes(v as PlanKey) ? (v as PlanKey) : "A");
export const POS_WORD: Record<string, string> = { QB: "quarterback", RB: "running back", WR: "wide receiver", TE: "tight end", OL: "offensive line", DL: "defensive line", LB: "linebacker", CB: "cornerback", S: "safety", PG: "point guard", SG: "shooting guard", SF: "small forward", PF: "power forward", C: "center" };
export const CLASS_WORD: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };
export const spotsOf = (sport: SportKey) => POSITIONS[sampleSport(sport)];

type Card = AthleteCard & { school_id: string | null; cur_school_id: string | null; redshirt: boolean };
export interface Man { id: string; name: string; pos: string; cls: string; tier: Tier; pay: number; years: string; runsOut: boolean; where: "back" | "out" | "in"; signed: boolean; stat: string; past: string }

export const clockYears = (cls: string, redshirt: boolean) => Math.max(0, 5 - (CLASS_YEARS[cls] ?? 5) - (redshirt ? 1 : 0));
const stable = (id: string) => [...id].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 7);

/** His moves before today, read from the invented season. A junior college is no four-year school, so it uses up nothing. */
export const earlier = (a: Pick<AthleteCard, "juco_school" | "status" | "origin_name" | "cur_name">) =>
  a.juco_school ? `Started at ${a.juco_school}, a junior college` : a.status === "committed" && a.origin_name ? `Moved once, from ${a.origin_name}` : "No earlier move";

function man(a: Card, law: Ctx["law"]): Man {
  // Under the signed law the five-year clock decides; today it is the class on the roster.
  const clock = clockYears(a.cls, a.redshirt), seasons = Math.max(0, 4 - (CLASS_YEARS[a.cls] ?? 4));
  const left = law === "signed" ? clock : seasons;
  const runsOut = left === 0;
  const years = runsOut ? "likely his last season" : law === "signed" ? `${left} ${left === 1 ? "year" : "years"} left` : `${left} more ${left === 1 ? "season" : "seasons"}`;
  const where = a.cur_school_id === GM_SCHOOL ? (a.school_id === GM_SCHOOL ? "back" : "in") : "out";
  const stat = `${a.stat_label.endsWith(" a game") ? (a.stat_value / 10).toFixed(1) : a.stat_value} ${a.stat_label}`;
  return { id: a.id, name: `${a.first} ${a.last}`, pos: a.position, cls: a.cls, tier: tierOf(a), pay: priv(a).pay, years, runsOut, where, signed: where === "back" && stable(a.id) % 100 < 72, stat, past: earlier(a) };
}
const search = (c: Ctx, f: Record<string, unknown>) => rows<Card>("tpi_search", { p_day: c.day, f: { sport: sampleSport(c.sport), ...f }, p_page: 1, p_size: 500 });

export async function roster(c: Ctx): Promise<Man[]> {
  return (await search(c, { school: GM_SCHOOL })).map((a) => man(a, c.law));
}
/** Players open to a signing today. The program's own players who are leaving are not candidates. */
export async function portal(c: Ctx): Promise<Man[]> {
  const list = (await search(c, { status: ["portal"] })).filter((a) => a.school_id !== GM_SCHOOL).map((a) => man(a, c.law));
  return list.sort((a, b) => b.pay - a.pay || a.id.localeCompare(b.id));
}
/** Who is on the team next season: returning players who have eligibility left, and arrivals. */
export const staying = (m: Man) => m.where !== "out" && !m.runsOut;

export interface PosRow { pos: string; target: number; now: Man[]; next: number; open: number }
export function byPosition(sport: SportKey, team: Man[]): PosRow[] {
  return spotsOf(sport).map((s) => {
    const here = team.filter((m) => m.pos === s.pos), next = here.filter(staying).length;
    return { pos: s.pos, target: s.target, now: here.filter((m) => m.where !== "out"), next, open: Math.max(0, s.target - next) };
  });
}
export const sum = (list: Man[]) => list.reduce((a, m) => a + m.pay, 0);
export function money(sport: SportKey, team: Man[]) {
  const next = team.filter(staying), signed = sum(next.filter((m) => m.signed)), promised = sum(next) - signed;
  return { budget: BUDGET[sport], signed, promised, free: BUDGET[sport] - signed - promised };
}
/** Most open spots first, as a share of what the position needs. */
export const thinnest = (list: PosRow[]) => [...list].filter((p) => p.open > 0).sort((a, b) => b.open / b.target - a.open / a.target || b.open - a.open);

export async function changes(c: Ctx): Promise<FeedEvent[]> {
  return (await rpc<FeedEvent[]>("tpi_feed", { p_day: c.day, p_all: false, p_teams: [GM_SCHOOL], p_aths: null, p_limit: 40 }) ?? []).filter((e) => e.sport === sampleSport(c.sport));
}
/** One line for a night without news: the next thing on the calendar. */
export function comingUp(c: Ctx): string {
  const w = WINDOWS[c.sport], today = dayDate(c.day), days = (to: string) => Math.round((Date.parse(to) - Date.parse(today)) / 86400000);
  const n = days(w.open), left = days(w.close);
  if (n > 0) return `The portal window opens in ${n} ${n === 1 ? "day" : "days"}, on ${w.text.replace(/ to .*/, "")}.`;
  if (left >= 0) return `The portal window is open. It closes ${left === 0 ? "today" : `in ${left} ${left === 1 ? "day" : "days"}`}.`;
  return "The portal window has closed. Players who entered can still choose a school.";
}
/** What an agency is told when the program shares its needs: positions only. */
export async function needPositions(c: Ctx): Promise<string[]> {
  return thinnest(byPosition(c.sport, await roster(c))).slice(0, 3).map((p) => p.pos);
}

export interface Signing { id: string; offer: number }
export type Plans = Record<PlanKey, Signing[]>;
export async function plans(c: Ctx): Promise<Plans> {
  const saved = (await read("gm"))[`plans_${c.sport}`] as Partial<Plans> | undefined;
  return { A: saved?.A ?? [], B: saved?.B ?? [], C: saved?.C ?? [] };
}
export async function savePlans(c: Ctx, next: Plans) {
  await write(c, "gm", { ...(await read("gm")), [`plans_${c.sport}`]: next });
}
