import { checkClaims } from "./claims";
import type { Desk, Kind, Learned, QueryRow, Settings, WorkRequest } from "./types";

export const KINDS: Record<Kind, { name: string; rate: number; lagWeeks: number; rule: string }> = {
  title: { name: "Title and description", rate: 0.6, lagWeeks: 3, rule: "half of the gap between today's click rate and the normal one for that position" },
  refresh: { name: "Content refresh", rate: 0.5, lagWeeks: 6, rule: "three places up, never above third, for searches now at positions 4 to 20" },
  merge: { name: "Merge pages", rate: 0.6, lagWeeks: 6, rule: "one page at 1.5 places above the best of today's, for searches the pages split" },
  restore: { name: "Redirect or canonical fix", rate: 0.8, lagWeeks: 4, rule: "60% of the clicks lost since the earlier period" },
  citation: { name: "Be cited in AI answers", rate: 0.4, lagWeeks: 6, rule: "the higher click rate of a cited page, where an AI Overview shows and leaves us out" },
  new: { name: "New page", rate: 0.3, lagWeeks: 12, rule: "monthly searches at position 9, if no page of ours already ranks" },
  speed: { name: "Page speed", rate: 0.5, lagWeeks: 4, rule: "no extra visits, only more orders from the visits a shop page already gets" },
};
export const HORIZON_WEEKS = 26;
const TEXT_KINDS: Kind[] = ["title", "refresh", "merge", "citation", "new"];
export const changesWording = (k: Kind) => TEXT_KINDS.includes(k);

export const TOP_RATES = [0.28, 0.15, 0.1, 0.07, 0.05, 0.04, 0.03, 0.025, 0.02, 0.018];
const DEEP: [number, number][] = [[15, 0.008], [20, 0.004], [30, 0.001]];

export function ctrAt(position: number, top: number[] = TOP_RATES): number {
  if (position <= 1) return top[0];
  const deeper = top[9] / TOP_RATES[9];
  const curve: [number, number][] = [...top.map((c, i): [number, number] => [i + 1, c]), ...DEEP.map(([p, c]): [number, number] => [p, c * deeper])];
  for (let i = 1; i < curve.length; i++) {
    const [p1, c1] = curve[i - 1], [p2, c2] = curve[i];
    if (position <= p2) return c1 + ((c2 - c1) * (position - p1)) / (p2 - p1);
  }
  return curve[curve.length - 1][1];
}

export function parseRates(text: string): number[] {
  const rates = text.split(/[\s,;]+/).filter(Boolean).map(Number);
  if (rates.length !== 10 || rates.some((r, i) => !(r > 0 && r <= 100) || (i > 0 && r > rates[i - 1]))) throw new Error("Give 10 percentages from position 1 to 10, none higher than the one before");
  return rates.map((r) => r / 100);
}

const TRACKING = /^(utm_\w+|gclid|fbclid|srsltid|msclkid)$/;
export function pageKey(url: string): string {
  const [head, query = ""] = url.trim().replace(/^https?:\/\//i, "").split("#")[0].split("?");
  const slash = head.indexOf("/");
  const host = (slash < 0 ? head : head.slice(0, slash)).toLowerCase();
  const path = slash < 0 ? "" : head.slice(slash).replace(/\/+$/, "");
  const kept = query.split("&").filter((p) => p && !TRACKING.test(p.split("=")[0]));
  return host + path + (kept.length ? `?${kept.join("&")}` : "");
}

const words = (s: string) => ` ${s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim()} `;
export const isBranded = (query: string, terms: string[]) =>
  terms.some((t) => t.trim() && (words(query).includes(words(t)) || (t.trim().length >= 5 && query.toLowerCase().replace(/\s/g, "").includes(t.trim().toLowerCase().replace(/\s/g, "")))));

export const isShop = (page: string, s: Settings) => page.split("/")[0] === s.shopHost.trim().toLowerCase();
export const isProductPage = (r: WorkRequest, s: Settings) => r.sells || r.pages.some((p) => isShop(p, s));
export const visitWorth = (shop: boolean, s: Settings) => (shop ? (s.shopConversion / 100) * s.orderValue : s.articleVisit);

export function factorFor(kind: Kind, learned: Learned[]): number {
  // The starting rate weighs as much as two past results, so one result cannot turn the list over by itself.
  const seen = learned.filter((l) => l.kind === kind).map((l) => Math.min(2, Math.max(0, l.ratio)));
  return (2 * KINDS[kind].rate + seen.reduce((a, b) => a + b, 0)) / (2 + seen.length);
}

export interface GainLine {
  query: string; page: string; impressions: number; from: number | null; to: number | null;
  aio: "none" | "cited" | "left out"; gain: number; note: string; keys: string[];
}
export interface Forecast {
  lines: GainLine[]; full: number; factor: number; visits: number; value: number;
  brandedClicks: number; clicks: number; brandedShare: number; shop: boolean; warnings: string[];
}

export function forecast(r: WorkRequest, d: Desk, taken: Map<string, string> = new Map()): Forecast {
  const s = d.settings, rateAt = (p: number) => ctrAt(p, s.topRates), shop = r.pages.some((p) => isShop(p, s)), product = isProductPage(r, s);
  const pages = new Set(r.pages);
  const all = d.rows.filter((x) => pages.has(x.page));
  const branded = all.filter((x) => isBranded(x.query, s.brandTerms));
  const own = all.filter((x) => !branded.includes(x));
  const warnings: string[] = [];
  const feature = (q: string) => d.features[q.toLowerCase()];
  const share = (q: string) => { const f = feature(q); return !f?.aio ? 1 : f.cited ? s.aioCited : s.aioUncited; };
  const lines: GainLine[] = [];
  const add = (x: { query: string; page: string; impressions: number }, from: number | null, to: number | null, gain: number, note: string, keys = [`${x.query}|${x.page}`]) => {
    const f = feature(x.query);
    const line: GainLine = { query: x.query, page: x.page, impressions: x.impressions, from, to, aio: !f?.aio ? "none" : f.cited ? "cited" : "left out", gain: Math.max(0, gain), note, keys };
    const holder = keys.map((k) => taken.get(k)).find(Boolean);
    if (line.gain > 0 && changesWording(r.kind) && product && checkClaims(x.query, true).level === "stop") Object.assign(line, { gain: 0, note: "Not counted: a product page may not answer this search" });
    else if (line.gain > 0 && holder) Object.assign(line, { gain: 0, note: `Already counted in "${holder}"` });
    lines.push(line);
  };

  if (r.kind !== "new" && !all.length) warnings.push("No search data for these pages in the export");
  if (r.kind === "title") for (const x of own) {
    const normal = rateAt(x.position) * share(x.query), now = x.impressions ? x.clicks / x.impressions : 0;
    if (x.position > 10) add(x, x.position, null, 0, "Below the first page: a title alone does not move it");
    else if (now >= normal) add(x, x.position, null, 0, `Already earns ${pct(now)}, normal is ${pct(normal)}`);
    else add(x, x.position, x.position, x.impressions * (normal - now) * 0.5, `Earns ${pct(now)}, normal is ${pct(normal)}`);
  }
  if (r.kind === "refresh") for (const x of own) {
    if (x.position < 4) add(x, x.position, null, 0, "Already near the top");
    else if (x.position > 20) add(x, x.position, null, 0, "Too far down for a refresh");
    else { const to = Math.max(3, x.position - 3); add(x, x.position, to, x.impressions * share(x.query) * (rateAt(to) - rateAt(x.position)), "Moves up"); }
  }
  if (r.kind === "merge") {
    for (const [query, group] of groupBy(own)) {
      const best = [...group].sort((a, b) => a.position - b.position)[0];
      if (group.length < 2) { add(best, best.position, null, 0, "Only one of these pages ranks, nothing to merge"); continue; }
      const to = Math.max(1, best.position - 1.5), impressions = group.reduce((a, x) => a + x.impressions, 0);
      const now = group.reduce((a, x) => a + x.impressions * rateAt(x.position), 0);
      add({ query, page: best.page, impressions }, best.position, to, share(query) * (impressions * rateAt(to) - now), `Split over ${group.length} pages today`, group.map((x) => `${x.query}|${x.page}`));
    }
    if (r.pages.length < 2) warnings.push("A merge needs at least two pages");
  }
  if (r.kind === "restore") {
    if (own.some((x) => x.prior === null)) warnings.push("The export has no clicks for the earlier period, so the loss cannot be measured");
    for (const x of own) if (x.prior !== null) add(x, x.position, null, (x.prior - x.clicks) * 0.6, x.prior > x.clicks ? `${num(x.prior)} clicks before, ${num(x.clicks)} now` : "Nothing lost");
  }
  if (r.kind === "citation") for (const x of own) {
    const f = feature(x.query);
    if (!f?.aio) add(x, x.position, null, 0, "No AI Overview on this search");
    else if (f.cited) add(x, x.position, null, 0, "Already cited");
    else if (x.position > 10) add(x, x.position, null, 0, "Below the first page: rarely picked as a source");
    else add(x, x.position, x.position, x.impressions * rateAt(x.position) * (s.aioCited - s.aioUncited), "AI Overview leaves us out");
  }
  if (r.kind === "new") {
    if (!r.terms.length) warnings.push("List the searches this page should answer, with their monthly volume");
    for (const t of r.terms) {
      const x = { query: t.query, page: r.pages[0] ?? "", impressions: t.searches };
      const have = d.rows.filter((y) => y.query.toLowerCase() === t.query.toLowerCase() && y.position <= 20).sort((a, b) => a.position - b.position)[0];
      if (isBranded(t.query, s.brandTerms)) add(x, null, null, 0, "Brand search");
      else if (have) {
        add(x, have.position, null, 0, `${have.page} is already at ${have.position.toFixed(1)}`);
        warnings.push(`"${t.query}": ${have.page} already ranks at ${have.position.toFixed(1)}. Refresh that page, a second one would compete with it.`);
      } else add(x, null, 9, t.searches * rateAt(9) * share(t.query), "No page of ours ranks", [`${t.query}|new`]);
    }
  }

  const full = lines.reduce((a, l) => a + l.gain, 0), factor = factorFor(r.kind, d.learned), visits = full * factor;
  const weeks = HORIZON_WEEKS - KINDS[r.kind].lagWeeks;
  const ownClicks = own.reduce((a, x) => a + x.clicks, 0), brandedClicks = branded.reduce((a, x) => a + x.clicks, 0);
  let monthly = visits * visitWorth(shop, s);
  if (r.kind === "speed") {
    monthly = shop ? own.filter((x) => isShop(x.page, s)).reduce((a, x) => a + x.clicks, 0) * visitWorth(true, s) * (s.speedLift / 100) * factor : 0;
    if (!shop) warnings.push("These pages sell nothing, so a faster page is worth doing for readers but has no measurable outcome here");
  }
  const clicks = ownClicks + brandedClicks;
  return { lines: lines.sort((a, b) => b.gain - a.gain), full, factor, visits, value: (monthly / 4) * weeks, brandedClicks, clicks, brandedShare: clicks ? brandedClicks / clicks : 0, shop, warnings };
}

function groupBy(rows: QueryRow[]): Map<string, QueryRow[]> {
  const m = new Map<string, QueryRow[]>();
  for (const x of rows) m.set(x.query, [...(m.get(x.query) ?? []), x]);
  return m;
}
export const num = (n: number) => Math.round(n).toLocaleString("en-US");
export const pct = (n: number) => `${(n * 100).toFixed(1)}%`;
export const usd = (n: number) => `$${num(n)}`;
