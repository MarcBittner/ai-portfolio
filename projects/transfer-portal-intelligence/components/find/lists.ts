// Saved searches in both worlds, and the ready ones a new visitor starts with.
import { allSample } from "./SampleSearch";
import { day, early, find, fromParams, reason, toParams } from "@/lib/askreal";
import { sb } from "@/lib/db";
import { REPORTED_BEFORE_WINDOW } from "@/lib/law";
import { dayDate } from "@/lib/domain";
import { filtersToQuery, type Filters } from "@/lib/filters";
import { listViews } from "@/lib/lists";
import { inches, ok } from "@/lib/queries";
import type { Find } from "@/lib/rnl";
import { sampleSport, type Ctx, type SportKey } from "@/lib/ui";

export interface ListCard {
  key: string; id?: number; name: string; total: number; why: string; href: string;
  names: { id: string; name: string; note: string }[];
  unseen: number;
  /** Only with the law shown as signed: how many matched under the old rule, and how many of them moved before. */
  law?: { before: number; moved: number };
}
export interface Stored { id: number; name: string; filters: Record<string, unknown>; seen_ids: string[]; seen_day: number }

export async function stored(vid: string): Promise<Stored[]> {
  return (await sb()).from("lists").select("id, name, filters, seen_ids, seen_day").eq("visitor", vid).order("id").then(ok<Stored>);
}

const READY: Record<SportKey, { key: string; name: string; f: Find }[]> = {
  football: [
    { key: "big", name: "Offensive and defensive linemen, 300 pounds or more", f: { status: ["portal"], pos: ["OL", "DL"], weight_min: 300 } },
    { key: "qb", name: "Quarterbacks with 2 years left or more", f: { status: ["portal"], pos: ["QB"], years: 2 } },
    { key: "wr", name: "Receivers who have moved before", f: { status: ["portal"], pos: ["WR"], moves_min: 1 } },
  ],
  basketball: [
    { key: "big", name: "Centers 6'10\" or taller who have started", f: { pos: ["C"], height_min: 82, started: true } },
    { key: "g", name: "Guards with 2 years left or more", f: { pos: ["G"], years: 2 } },
    { key: "f", name: "Forwards who have moved before", f: { pos: ["F"], moves_min: 1 } },
  ],
};

/** The ids a saved search holds now, newest first: what "new since you looked" is measured against. */
export async function memberIds(f: Find, sport: SportKey, law: Ctx["law"]): Promise<string[]> {
  return (await find({ ...f, sort: "newest" }, sport, law, 200)).rows.map((r) => r.id);
}

async function realCard(c: Ctx, key: string, name: string, f: Find, saved?: Stored): Promise<ListCard> {
  const portal = !!f.status?.includes("portal");
  const signed = c.law === "signed";
  const [all, week, before, movedOnes] = await Promise.all([
    find({ ...f, sort: portal ? "newest" : undefined }, c.sport, c.law, saved ? 200 : 3),
    portal ? find({ ...f, days: 7 }, c.sport, c.law, 1) : null,
    signed && f.years ? find(f, c.sport, "unsigned", 1) : null,
    signed && f.moves_max !== 0 ? find({ ...f, moves_min: Math.max(1, f.moves_min ?? 1) }, c.sport, c.law, 1) : null,
  ]);
  const sameRule = !saved || saved.filters.law === c.law;
  const seen = new Set(saved?.seen_ids ?? []);
  const fresh = saved && sameRule ? all.rows.filter((r) => !seen.has(r.id)) : [];
  const why = fresh.length ? `${fresh.length} new since you last looked.`
    : week ? (week.total ? `${week.total} new in the last 7 days.` : "None new in the last 7 days.")
    : "On rosters this season.";
  const shown = (fresh.length ? fresh : all.rows).slice(0, 3);
  const u = toParams(f);
  u.set("edited", "1");
  return {
    key, id: saved?.id, name, total: all.total, why, unseen: fresh.length, law: signed ? { before: before?.total ?? all.total, moved: movedOnes?.total ?? 0 } : undefined, href: `/coach/search?${u}`,
    names: shown.map((r) => ({ id: r.id, name: r.name, note: `${r.team_name}. ${portal && r.status_date ? `${REPORTED_BEFORE_WINDOW(c.sport, r.status_date) ? "Reported" : "Entered"} ${day(r.status_date)}.` : reason(r, undefined, all.starts[r.id])}` })),
  };
}

export async function realLists(c: Ctx): Promise<{ saved: ListCard[]; ready: ListCard[] }> {
  const mine = (await stored(c.vid)).filter((l) => l.filters.real && l.filters.sport === c.sport);
  const [saved, ready] = await Promise.all([
    Promise.all(mine.map((l) => realCard(c, `s${l.id}`, l.name, fromParams(Object.fromEntries(new URLSearchParams(String(l.filters.params ?? "")))), l))),
    Promise.all(READY[c.sport].map((r) => realCard(c, r.key, r.name, r.f))),
  ]);
  return { saved, ready };
}

const SAMPLE_READY: Record<SportKey, { key: string; name: string; f: Filters }[]> = {
  football: [
    { key: "big", name: "Linemen of 290 pounds or more", f: { status: ["portal"], position: ["OL", "DL"], weight_min: 290 } },
    { key: "qb", name: "Quarterbacks with 2 years left or more", f: { status: ["portal"], position: ["QB"], elig_min: 2 } },
    { key: "db", name: "Corners and safeties without an agent", f: { status: ["portal"], position: ["CB", "S"], agent: "no" } },
  ],
  basketball: [
    { key: "g", name: "Guards with 2 years left or more", f: { status: ["portal"], position: ["PG", "SG"], elig_min: 2 } },
    { key: "big", name: "Big men", f: { status: ["portal"], position: ["PF", "C"] } },
    { key: "f", name: "Small forwards", f: { status: ["portal"], position: ["SF"] } },
  ],
};

export async function sampleLists(c: Ctx): Promise<{ saved: ListCard[]; ready: ListCard[] }> {
  const sport = sampleSport(c.sport);
  const [all, views] = await Promise.all([stored(c.vid), listViews(c.vid, c.day)]);
  const real = new Set(all.filter((l) => l.filters.real).map((l) => l.id));
  const today = day(dayDate(c.day));
  const href = (f: Filters) => `/coach/search?${filtersToQuery({ ...f, sport: undefined })}&edited=1`;
  const person = (a: { id: string; first: string; last: string; position: string; height: number; weight: number; origin_name: string | null; juco_school: string | null }) =>
    ({ id: a.id, name: `${a.first} ${a.last}`, note: `${a.position}, ${inches(a.height)}, ${a.weight} pounds, from ${a.origin_name ?? a.juco_school ?? "a school not named"}.` });
  const saved = views.filter((v) => !real.has(v.id) && v.filters.sport === sport).map((v) => ({
    key: `s${v.id}`, id: v.id, name: v.name, total: v.total, href: href(v.filters), unseen: v.joined.length + v.left.length,
    why: v.joined.length || v.left.length ? `${v.joined.length} joined and ${v.left.length} left since ${day(dayDate(Math.max(1, v.seen_day)))}.` : "No change since you last looked.",
    names: v.joined.slice(0, 3).map(person),
  }));
  const ready = await Promise.all(SAMPLE_READY[c.sport].map(async (r) => {
    const rows = (await allSample(c.vid, c.day, { ...r.f, sport })).sort((a, b) => (b.entry_day ?? -99) - (a.entry_day ?? -99));
    const now = rows.filter((a) => a.entry_day === c.day).length;
    return { key: r.key, name: r.name, total: rows.length, href: href(r.f), unseen: 0, why: now ? `${now} new on ${today}.` : `None new on ${today}.`, names: rows.slice(0, 3).map(person) };
  }));
  return { saved, ready };
}
