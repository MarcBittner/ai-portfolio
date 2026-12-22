export type PageType = "Article" | "Home" | "Section" | "Video";
export type Metric = "lcp" | "inp" | "cls";

export const PAGE_TYPES: PageType[] = ["Article", "Home", "Section", "Video"];
export const METRICS: Metric[] = ["lcp", "inp", "cls"];
// "Good" thresholds at the 75th percentile: https://web.dev/articles/vitals
export const BUDGET: Record<Metric, number> = { lcp: 2500, inp: 200, cls: 0.1 };

export type Release = {
  id: string;
  time: string;
  minute: number;
  system: string;
  title: string;
  pages: PageType[];
  flag: boolean;
};

export const RELEASES: Release[] = [
  { id: "R1", time: "06:10", minute: 370, system: "WordPress VIP CMS", title: "New related-stories block", pages: ["Article", "Section"], flag: false },
  { id: "R2", time: "07:35", minute: 455, system: "Ad stack", title: "Header bidding loads before the lead image", pages: ["Article"], flag: true },
  { id: "R3", time: "09:05", minute: 545, system: "Python content API", title: "Cache key now includes edition", pages: ["Home", "Section"], flag: false },
  { id: "R4", time: "10:40", minute: 640, system: "Next.js front end", title: "Live-blog module on the home page", pages: ["Home"], flag: true },
];

export const START_MINUTE = 300;
export const NOW_MINUTE = 690;

const BASE: Record<PageType, Record<Metric, number>> = {
  Article: { lcp: 1900, inp: 140, cls: 0.05 },
  Home: { lcp: 2050, inp: 140, cls: 0.06 },
  Section: { lcp: 1800, inp: 130, cls: 0.04 },
  Video: { lcp: 2000, inp: 160, cls: 0.05 },
};

const EFFECT: Record<string, Partial<Record<Metric, number>>> = {
  R1: { lcp: 60 },
  R2: { lcp: 1750, inp: 45, cls: 0.11 },
  R3: { lcp: -90 },
  R4: { inp: 25 },
};

export type Sample = { minute: number; page: PageType } & Record<Metric, number>;

function random(seed: number) {
  let s = seed;
  return () => (s = (s * 48271) % 2147483647) / 2147483647;
}

export function samples(rolledBack: Record<string, number> = {}, until = NOW_MINUTE): Sample[] {
  const next = random(20261);
  const out: Sample[] = [];
  for (let minute = START_MINUTE; minute < until; minute += 1) {
    for (const page of PAGE_TYPES) {
      const spread = 0.75 + next() * 0.5;
      const s: Sample = { minute, page, ...BASE[page] };
      for (const r of RELEASES) {
        const off = rolledBack[r.id];
        if (minute < r.minute || !r.pages.includes(page) || (off !== undefined && minute >= off)) continue;
        for (const m of METRICS) s[m] += EFFECT[r.id][m] ?? 0;
      }
      for (const m of METRICS) s[m] *= spread;
      out.push(s);
    }
  }
  return out;
}
