/** Every sentence about a county, from its counts. */
import { type County, type Model, YEARS } from "./atlas";

export const n = (value: number) => value.toLocaleString("en-US");
export const fullName = (c: County) => (c.name === c.state ? c.name : `${c.name}, ${c.state}`);
/** The first census here also stands for the years before it. */
export const when = (year: number) => (year === 1900 ? "1900 or before" : String(year));

export function countySentence(c: County): string {
  if (c.top === 2020) return `${fullName(c)} had the most people in 2020: ${n(c.most)}. That is its largest count yet.`;
  return `${fullName(c)} had the most people in ${when(c.top)}: ${n(c.most)}. In 2020 it had ${n(c.now)}.`;
}

export function ordinal(value: number): string {
  const tail = value % 100;
  const end = tail > 10 && tail < 14 ? "th" : ["th", "st", "nd", "rd"][value % 10] ?? "th";
  return `${n(value)}${end}`;
}

export function placeSentence(model: Model, c: County): string {
  const same = model.atlas.facts.byCensus[YEARS.indexOf(c.top)];
  return `One of ${n(same)} counties largest in ${when(c.top)}. ` +
    `It is ${ordinal(model.rank[c.i])} of ${n(model.counties.length)} by people in 2020.`;
}

export function within(c: County): { year: number; people: number } | null {
  if (c.since === null) return null;
  let found: { year: number; people: number } | null = null;
  c.counts.forEach((people, k) => {
    if (people !== null && YEARS[k] >= c.since! && (!found || people >= found.people)) found = { year: YEARS[k], people };
  });
  return found;
}

export function borderSentence(c: County): string {
  const kept = within(c);
  if (c.since === null || c.top >= c.since || !kept) return "";
  return `Its borders last changed much after that count (they date from ${c.since}). ` +
    `Counting only later censuses, it was largest in ${kept.year}: ${n(kept.people)}.`;
}

const plain = (s: string) => s.toLowerCase().replace(/[^a-z0-9ñ ]+/g, " ").split(" ").filter(Boolean);

/** Counties whose name and state hold every typed word as a beginning; the nearest names first. */
export function search(model: Model, typed: string, limit = 8): number[] {
  const words = plain(typed);
  if (!words.length) return [];
  const scored: [number, number, number][] = [];
  for (const c of model.counties) {
    const own = plain(c.name), all = own.concat(plain(c.state));
    if (!words.every((w) => all.some((a) => a.startsWith(w)))) continue;
    const score = own.join(" ").startsWith(words.join(" ")) ? 0 : own[0].startsWith(words[0]) ? 1 : 2;
    scored.push([score, -c.now, c.i]);
  }
  return scored.sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, limit).map((s) => s[2]);
}
