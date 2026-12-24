import { hasPhrase, words } from "./text";
import type { Causes, Cell, Curve, Data, Diagnosis, ExportRow, PageDiag, QueryDiag, Section, Settings, TrackerRow } from "./types";

export const DEFAULT_CURVE: Curve = { a: 0.28, b: 1.05, source: "default", bins: 0 };
const MIN_REVENUE_SESSIONS = 100;

export const ctrAt = (curve: Curve, position: number) => Math.min(0.6, curve.a * Math.max(1, position) ** -curve.b);

export const sectionOf = (page: string): Section =>
  /^(shop|store)\./.test(page) || /\/(products|collections)(\/|$)/.test(page) ? "shop" : "learn";

export function isBranded(query: string, terms: string[]): boolean {
  const q = words(query);
  return terms.some((t) => hasPhrase(q, words(t)));
}

/** Weighted least squares on log(click rate) against log(position), one point per whole position. */
export function fitCurve(rows: ExportRow[]): Curve {
  const bins = new Map<number, { clicks: number; impressions: number; positions: number }>();
  for (const r of rows) {
    if (r.position > 20) continue;
    const key = Math.round(r.position);
    const b = bins.get(key) ?? { clicks: 0, impressions: 0, positions: 0 };
    b.clicks += r.clicks;
    b.impressions += r.impressions;
    b.positions += r.position * r.impressions;
    bins.set(key, b);
  }
  const points = [...bins.values()].filter((b) => b.clicks >= 10)
    .map((b) => ({ x: Math.log(b.positions / b.impressions), y: Math.log(b.clicks / b.impressions), w: b.clicks }));
  if (points.length < 5) return DEFAULT_CURVE;
  const sum = (f: (p: (typeof points)[0]) => number) => points.reduce((t, p) => t + p.w * f(p), 0);
  const w = sum(() => 1);
  const mx = sum((p) => p.x) / w;
  const my = sum((p) => p.y) / w;
  const slope = sum((p) => (p.x - mx) * (p.y - my)) / sum((p) => (p.x - mx) ** 2);
  const a = Math.exp(my - slope * mx);
  if (!(slope < -0.3 && slope > -2.5 && a > 0.03 && a < 0.7)) return DEFAULT_CURVE;
  return { a, b: -slope, source: "fitted", bins: points.length };
}

export function decompose(prev: Cell | null, cur: Cell | null, curve: Curve, aiChanged: boolean): Causes {
  const out: Causes = { demand: 0, ranking: 0, ai: 0, snippet: 0 };
  const rest: "ai" | "snippet" = aiChanged ? "ai" : "snippet";
  if (!prev || !cur) {
    out.ranking = (cur?.clicks ?? 0) - (prev?.clicks ?? 0);
    return out;
  }
  if (prev.clicks === 0) {
    out[prev.position - cur.position >= 1 ? "ranking" : rest] = cur.clicks;
    return out;
  }
  const rate = prev.clicks / prev.impressions;
  const shift = (Math.max(1, cur.position) / Math.max(1, prev.position)) ** -curve.b;
  const expected = cur.impressions * rate * shift;
  // Crossing the first page changes how often a result is seen at all, so those impressions are not demand.
  const crossed = Math.abs(cur.position - prev.position) > 1 && Math.max(cur.position, prev.position) > 10;
  out.demand = crossed ? 0 : (cur.impressions - prev.impressions) * rate;
  out.ranking = expected - prev.clicks - out.demand;
  out[rest] = cur.clicks - expected;
  return out;
}

export const addCauses = (list: Causes[]): Causes =>
  list.reduce<Causes>((t, c) => ({ demand: t.demand + c.demand, ranking: t.ranking + c.ranking, ai: t.ai + c.ai, snippet: t.snippet + c.snippet }),
    { demand: 0, ranking: 0, ai: 0, snippet: 0 });

/** Searches with an answer that is tracked, and how many of those answers leave the site out. */
export function answerCells(t: TrackerRow | null): { cited: number; tracked: number } {
  if (!t) return { cited: 0, tracked: 0 };
  const cells = [t.now === "none" ? null : t.now === "cited", t.chatgpt, t.perplexity, t.gemini].filter((c) => c !== null);
  return { cited: cells.filter(Boolean).length, tracked: cells.length };
}

const weighted = (cells: Cell[]) => {
  const seen = cells.reduce((t, c) => t + c.impressions, 0);
  return seen ? cells.reduce((t, c) => t + c.position * c.impressions, 0) / seen : null;
};
const total = (rows: { clicks: number }[]) => rows.reduce((t, r) => t + r.clicks, 0);

export function diagnose(data: Data, settings: Settings): Diagnosis {
  const tracker = new Map(data.tracker.map((t) => [t.query, t]));
  const kinds = new Map<string, "open" | "branded" | "hidden">();
  const kind = (query: string) => {
    let k = kinds.get(query);
    if (!k) kinds.set(query, (k = !query ? "hidden" : isBranded(query, settings.brandTerms) ? "branded" : "open"));
    return k;
  };
  const split = (rows: ExportRow[], k: string) => rows.filter((r) => kind(r.query) === k);

  const openPrev = split(data.prev, "open");
  const openCur = split(data.cur, "open");
  const curve = fitCurve(openPrev.filter((r) => (tracker.get(r.query)?.before ?? "none") === "none"));

  const joined = new Map<string, QueryDiag>();
  const put = (r: ExportRow, side: "prev" | "cur") => {
    const key = r.page + "\n" + r.query;
    const q = joined.get(key) ?? { page: r.page, query: r.query, prev: null, cur: null, tracker: tracker.get(r.query) ?? null, demand: 0, ranking: 0, ai: 0, snippet: 0 };
    q[side] = { clicks: r.clicks, impressions: r.impressions, position: r.position };
    joined.set(key, q);
  };
  openPrev.forEach((r) => put(r, "prev"));
  openCur.forEach((r) => put(r, "cur"));

  const byPage = new Map<string, QueryDiag[]>();
  for (const q of joined.values()) {
    const changed = !!q.tracker && (q.tracker.before === "none") !== (q.tracker.now === "none");
    Object.assign(q, decompose(q.prev, q.cur, curve, changed));
    const list = byPage.get(q.page);
    if (list) list.push(q);
    else byPage.set(q.page, [q]);
  }

  const revenue = new Map(data.revenue.map((r) => [r.page, r]));
  const alive = new Set(data.cur.map((r) => r.page));
  const pages: PageDiag[] = [...byPage].map(([page, queries]) => {
    const section = sectionOf(page);
    const r = revenue.get(page);
    const known = r && r.sessions >= MIN_REVENUE_SESSIONS;
    return {
      page, section, queries, ...addCauses(queries),
      clickValue: known ? r.revenue / r.sessions : section === "shop" ? settings.shopClickValue : settings.articleClickValue,
      before: total(queries.flatMap((q) => q.prev ?? [])), now: total(queries.flatMap((q) => q.cur ?? [])),
      positionBefore: weighted(queries.flatMap((q) => q.prev ?? [])), positionNow: weighted(queries.flatMap((q) => q.cur ?? [])),
      left: !alive.has(page),
    };
  });

  const topics = settings.pushes.map((p) => words(p.topic));
  const named = (rows: ExportRow[]) => total(split(rows, "branded").filter((r) => topics.some((t) => hasPhrase(words(r.query), t))));
  const cells = data.tracker.map(answerCells);
  return {
    curve, pages, causes: addCauses(pages),
    pushClicks: named(data.cur) - named(data.prev),
    answers: { cited: cells.reduce((t, c) => t + c.cited, 0), tracked: cells.reduce((t, c) => t + c.tracked, 0) },
    totals: {
      before: total(data.prev), now: total(data.cur),
      brandedBefore: total(split(data.prev, "branded")), brandedNow: total(split(data.cur, "branded")),
      openBefore: total(openPrev), openNow: total(openCur),
      hiddenBefore: total(split(data.prev, "hidden")), hiddenNow: total(split(data.cur, "hidden")),
    },
  };
}
