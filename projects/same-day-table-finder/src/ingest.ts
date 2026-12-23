import { HARBOR, PERCH, TABLECAST, EDITORS_LIST } from "./feeds.js";

export interface Slot {
  source: string;
  key: string;
  name: string;
  area: string;
  cuisine: string;
  price: number;
  quiet: boolean;
  time: number;
  seats: number;
}
export interface Rejected { source: string; reason: string; row: string }

export const venueKey = (name: string) => name.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]/g, "");
const title = (s: string) => s.trim().replace(/\s+/g, " ").toLowerCase().replace(/(^| )\w/g, (c) => c.toUpperCase());
const AREAS: Record<string, string> = { soho: "SoHo" };
const area = (s: string) => AREAS[s.trim().toLowerCase()] ?? title(s);

export function minutes(text: string): number | null {
  const m = /^(\d{1,2}):?(\d{2})\s*(AM|PM)?$/i.exec(text.trim());
  if (!m) return null;
  let h = Number(m[1]);
  const min = Number(m[2]);
  if (m[3]) h = (h % 12) + (m[3].toUpperCase() === "PM" ? 12 : 0);
  return h < 24 && min < 60 ? h * 60 + min : null;
}

type Raw = [source: string, name: string, area: string, cuisine: string, price: number, noise: string, time: string, seats: number];

function rows(): Raw[] {
  return [
    ...HARBOR.map((r): Raw => ["Harbor", r.restaurant, r.hood, r.cuisine, r.price.length, r.noise, r.time, r.seats]),
    ...PERCH.data.map((r): Raw => ["Perch", r.venue_name, r.area, r.kind, r.price_level, r.ambience, r.slot, r.party_max]),
    ...TABLECAST.split("\n").slice(1).map((line): Raw => {
      const [n, a, c, p, s, t, k] = line.split("|");
      return ["Tablecast", n, a, c, Number(p), s, t, Number(k)];
    }),
  ];
}

export function ingest() {
  const slots = new Map<string, Slot>();
  const rejected: Rejected[] = [];
  let read = 0;
  let duplicates = 0;
  for (const [source, name, a, cuisine, price, noise, when, seats] of rows()) {
    read++;
    const key = venueKey(name);
    const time = minutes(when);
    const reason =
      time === null ? `unreadable time "${when}"`
      : !(seats > 0) ? "no seats"
      : !EDITORS_LIST.includes(key) ? "not on the editors' list"
      : null;
    if (reason !== null || time === null) {
      rejected.push({ source, reason: reason!, row: name });
      continue;
    }
    const id = `${key}@${time}`;
    const seen = slots.get(id);
    if (seen) {
      duplicates++;
      seen.source += `, ${source}`;
      seen.seats = Math.max(seen.seats, seats);
      continue;
    }
    slots.set(id, { source, key, name: title(name), area: area(a), cuisine: cuisine.toLowerCase(), price, quiet: noise.toLowerCase() === "quiet", time, seats });
  }
  return { slots: [...slots.values()], rejected, read, duplicates };
}
