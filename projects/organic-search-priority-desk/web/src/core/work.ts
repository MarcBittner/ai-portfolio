import { checkClaims } from "./claims";
import { answerCells, ctrAt, sectionOf } from "./model";
import { num, plural, pos, rough, shortPage, slugWords, words } from "./text";
import type { ClaimCheck, Diagnosis, Evaluated, Hours, PageDiag, QueryDiag, Range, Settings, WorkItem, WorkType } from "./types";

export const HOURS: Record<WorkType, Omit<Hours, "claims">> = {
  restore: { dev: 4, content: 0, seo: 2 },
  snippet: { dev: 0, content: 0, seo: 2 },
  refresh: { dev: 0, content: 16, seo: 2 },
  cite: { dev: 2, content: 8, seo: 3 },
  consolidate: { dev: 4, content: 6, seo: 3 },
  technical: { dev: 16, content: 0, seo: 2 },
  new: { dev: 0, content: 14, seo: 3 },
};
const NEW_PAGE_POSITION = 8;
const STOP = new Set(["a", "an", "the", "for", "of", "on", "in", "to", "and", "is", "are", "what", "how", "do", "does", "best", "my"]);

interface Potential { clicks: number; answers: number; basis: string }
const nothing = (basis: string): Potential => ({ clicks: 0, answers: 0, basis });
const sum = <T,>(list: T[], f: (x: T) => number) => list.reduce((t, x) => t + f(x), 0);
const quote = (list: QueryDiag[]) =>
  `“${list[0].query}”` + (list.length > 1 ? ` and ${plural(list.length - 1, "more search", "more searches")}` : "");
const average = (list: QueryDiag[], side: "prev" | "cur") => {
  const cells = list.flatMap((q) => q[side] ?? []);
  return cells.length ? sum(cells, (c) => c.position * c.impressions) / sum(cells, (c) => c.impressions) : null;
};

/** What did happen on the page, for a request aimed at the wrong cause. */
export function whatHappened(p: PageDiag): string {
  const parts: [number, string][] = [[p.ranking, "to a lower position"], [p.ai, "to a new AI answer"], [p.snippet, "to a weaker click rate"], [p.demand, "to fewer searches"]];
  const lost = parts.filter(([n]) => n <= -Math.max(10, p.before * 0.02)).sort((a, b) => a[0] - b[0]);
  if (!lost.length) return "The page has no loss worth a change.";
  return `It lost ${lost.map(([n, why]) => `${num(-n)} clicks ${why}`).join(" and ")}.`;
}

function rankingLosses(p: PageDiag) {
  return p.queries.filter((q) => q.prev && q.ranking < 0 && (!q.cur || q.cur.position - q.prev.position >= 0.7)).sort((a, b) => a.ranking - b.ranking);
}

function snippetGaps(p: PageDiag, d: Diagnosis) {
  return p.queries.flatMap((q) => {
    if (!q.cur || q.cur.position > 10 || (q.tracker && q.tracker.now !== "none")) return [];
    const should = q.cur.impressions * ctrAt(d.curve, q.cur.position);
    const gap = should - q.cur.clicks;
    return gap > 2 * Math.sqrt(should) && gap > 0.15 * should ? [{ q, should, gap }] : [];
  }).sort((a, b) => b.gap - a.gap);
}

/** One page answers for each search, so the same missing citation is never counted twice. */
export function answerOwner(d: Diagnosis): Map<string, string> {
  const best = new Map<string, { page: string; clicks: number }>();
  for (const p of d.pages) for (const q of p.queries) {
    if (q.cur && q.cur.clicks > (best.get(q.query)?.clicks ?? -1)) best.set(q.query, { page: p.page, clicks: q.cur.clicks });
  }
  return new Map([...best].map(([query, b]) => [query, b.page]));
}

export function answerGaps(p: PageDiag, owner: Map<string, string>) {
  return p.queries.flatMap((q) => {
    const { cited, tracked } = answerCells(q.tracker);
    if (!q.cur || q.cur.position > 20 || tracked === cited || owner.get(q.query) !== p.page) return [];
    return [{ q, missing: tracked - cited, tracked, searches: (q.cur.impressions * (tracked - cited)) / tracked }];
  }).sort((a, b) => b.searches - a.searches);
}

/** Searches where two pages of the same site section are both shown, each with a real part of the impressions. */
function competing(keep: PageDiag, other: PageDiag) {
  return keep.queries.flatMap((a) => {
    const b = other.queries.find((q) => q.query === a.query);
    if (!a.cur || !b?.cur) return [];
    const least = Math.min(a.cur.impressions, b.cur.impressions);
    if (least < 100 || least < 0.3 * Math.max(a.cur.impressions, b.cur.impressions)) return [];
    return [{ a, b }];
  });
}

function potential(item: WorkItem, d: Diagnosis, s: Settings, owner: Map<string, string>): Potential {
  if (item.type === "new") {
    const key = (t: string) => words(t).filter((w) => !STOP.has(w)).sort().join(" ");
    const wanted = key(item.wording);
    const rival = wanted && d.pages.flatMap((p) => p.queries).filter((q) => q.cur && key(q.query) === wanted).sort((a, b) => b.cur!.clicks - a.cur!.clicks)[0];
    if (rival) return nothing(`${shortPage(rival.page)} already ranks at ${pos(rival.cur!.position)} for “${rival.query}”. A second page would compete with it.`);
    const searches = item.searches ?? 0;
    if (!searches) return nothing("No search volume given, so there is no outcome to promise.");
    const clicks = searches * ctrAt(d.curve, NEW_PAGE_POSITION);
    return { clicks, answers: 0, basis: `${num(searches)} searches at position ${NEW_PAGE_POSITION}, where this site's pages get ${(ctrAt(d.curve, NEW_PAGE_POSITION) * 100).toFixed(1)}% of clicks.` };
  }
  const p = d.pages.find((x) => x.page === item.pages[0]);
  if (!p) return nothing("This page has no non-branded searches in either export, so nothing can be estimated.");

  switch (item.type) {
    case "restore":
      if (!p.left) return nothing(`The page is still in the results at ${pos(p.positionNow)}. ${whatHappened(p)}`);
      return { clicks: p.before, answers: 0, basis: `Every search for this page is gone from the results at once. It had ${num(p.before)} clicks. That is a broken page, not a weak one.` };
    case "refresh": {
      if (p.left) return nothing("The page is gone from the results. New text cannot rank until the page is back.");
      const lost = rankingLosses(p);
      const clicks = -sum(lost, (q) => q.ranking);
      if (clicks < 1) return nothing(`Position held (${pos(p.positionBefore)} to ${pos(p.positionNow)}), so there is no ranking to win back. ${whatHappened(p)}`);
      return { clicks, answers: 0, basis: `Position ${pos(average(lost, "prev"))} to ${pos(average(lost, "cur"))} on ${quote(lost)} cost ${num(clicks)} clicks.` };
    }
    case "technical": {
      const clicks = -sum(rankingLosses(p), (q) => q.ranking);
      if (clicks < 1) return nothing(`Nothing on this page lost its position, so faster or cleaner code has no clicks to win back here. ${whatHappened(p)}`);
      return { clicks, answers: 0, basis: `${num(clicks)} clicks were lost to position. Code alone seldom wins them back, so the success rate is low.` };
    }
    case "snippet": {
      const gaps = snippetGaps(p, d);
      if (!gaps.length) return nothing(`The page gets the clicks its position should bring. ${whatHappened(p)}`);
      const clicks = sum(gaps, (g) => g.gap);
      return { clicks, answers: 0, basis: `At position ${pos(average(gaps.map((g) => g.q), "cur"))} ${quote(gaps.map((g) => g.q))} should bring ${num(sum(gaps, (g) => g.should))} clicks and brings ${num(sum(gaps, (g) => g.q.cur!.clicks))}. No AI answer explains it.` };
    }
    case "cite": {
      const gaps = answerGaps(p, owner);
      if (!gaps.length) return nothing(`No tracked AI answer leaves this page out. ${whatHappened(p)}`);
      const answers = sum(gaps, (g) => g.searches);
      const clicks = sum(gaps.filter((g) => g.q.tracker!.now === "shown"), (g) => g.q.cur!.clicks) * s.citedLift;
      const took = p.ai < -1 ? ` A new AI answer took ${num(-p.ai)} clicks.` : "";
      return { clicks, answers, basis: `${sum(gaps, (g) => g.missing)} of ${sum(gaps, (g) => g.tracked)} tracked AI answers on ${quote(gaps.map((g) => g.q))} leave this page out.${took}` };
    }
    case "consolidate": {
      const other = d.pages.find((x) => x.page === item.pages[1]);
      const pairs = other ? competing(p, other) : [];
      if (!pairs.length) return nothing("No search shows both pages, so merging them wins nothing.");
      const clicks = Math.max(0, sum(pairs, ({ a, b }) => {
        const best = Math.min(...[a.prev, a.cur, b.prev, b.cur].flatMap((c) => c?.position ?? []));
        return Math.max(a.cur!.impressions, b.cur!.impressions) * ctrAt(d.curve, best) - a.cur!.clicks - b.cur!.clicks;
      }));
      return { clicks, answers: 0, basis: `${shortPage(p.page)} (${pos(average(pairs.map((x) => x.a), "cur"))}) and ${shortPage(other!.page)} (${pos(average(pairs.map((x) => x.b), "cur"))}) are shown for the same ${plural(pairs.length, "search", "searches")}: ${quote(pairs.map((x) => x.a))}.` };
    }
  }
}

const range = (base: number, rate: number): Range => ({ base, expected: base * rate, low: rough(base * rate * 0.5), high: rough(Math.min(base, base * rate * 1.5)) });

function claimsFor(item: WorkItem, p: PageDiag | undefined, section: "shop" | "learn"): ClaimCheck {
  const code = ["restore", "technical", "consolidate"].includes(item.type);
  if (code && !item.wording) return { level: "green", hours: 0, reasons: ["No new wording is published."] };
  const top = [...(p?.queries ?? [])].sort((a, b) => (b.cur?.clicks ?? 0) - (a.cur?.clicks ?? 0)).slice(0, 3).map((q) => q.query);
  const check = checkClaims(item.wording, [slugWords(item.pages[0]), ...top].join(" ; "), section);
  return check.hours && item.type === "snippet" ? { ...check, hours: 1 } : check;
}

export function evaluate(item: WorkItem, d: Diagnosis, s: Settings, owner = answerOwner(d)): Evaluated {
  const p = d.pages.find((x) => x.page === item.pages[0]);
  const section = p?.section ?? sectionOf(item.pages[0]);
  const pot = potential(item, d, s, owner);
  const clicks = range(pot.clicks, s.rates[item.type]);
  const answers = range(pot.answers, s.rates[item.type]);
  const claims = claimsFor(item, p, section);
  const clickValue = p?.clickValue ?? (section === "shop" ? s.shopClickValue : s.articleClickValue);
  const before = sum(item.pages, (page) => d.pages.find((x) => x.page === page)?.now ?? 0);
  return {
    ...item, claims, clicks, answers, before, basis: pot.basis,
    hours: { ...HOURS[item.type], claims: claims.hours, ...item.hours },
    value: clicks.expected * clickValue + (answers.expected / 1000) * s.answerValue,
    readable: 2 * Math.sqrt(2 * Math.max(before, item.type === "restore" ? clicks.base : 0)),
  };
}

const title = (type: WorkType, pages: string[]) => {
  const name = slugWords(pages[0]);
  if (type === "consolidate") return `Merge ${slugWords(pages[1])} into ${name}`;
  return { restore: `Bring back ${name}`, snippet: `New title and description: ${name}`, refresh: `Refresh ${name}`, cite: `Get ${name} cited in AI answers`, technical: `Speed or template fix: ${name}`, new: name }[type];
};
export const workId = (type: WorkType, pages: string[]) => type + ":" + pages.join("+");
export const makeItem = (type: WorkType, pages: string[], more: Partial<WorkItem> = {}): WorkItem =>
  ({ id: workId(type, pages), type, pages, title: title(type, pages), wording: "", requester: "", source: "found", ...more });

/** Work the exports themselves ask for. */
export function findWork(d: Diagnosis): WorkItem[] {
  const owner = answerOwner(d);
  const found: WorkItem[] = [];
  for (const p of d.pages) {
    if (p.left) {
      if (p.before >= 30) found.push(makeItem("restore", [p.page]));
      continue;
    }
    if (-sum(rankingLosses(p), (q) => q.ranking) >= Math.max(20, 0.05 * p.before)) found.push(makeItem("refresh", [p.page]));
    if (snippetGaps(p, d).length) found.push(makeItem("snippet", [p.page]));
    if (answerGaps(p, owner).length) found.push(makeItem("cite", [p.page]));
  }
  const byQuery = new Map<string, PageDiag[]>();
  const seen = (p: PageDiag, query: string) => p.queries.find((q) => q.query === query)?.cur?.impressions ?? 0;
  for (const p of d.pages) for (const q of p.queries) if (q.cur) {
    // The two most shown pages of a section are enough: a third is a later merge.
    const key = p.section + "\n" + q.query;
    byQuery.set(key, [...(byQuery.get(key) ?? []), p].sort((a, b) => seen(b, q.query) - seen(a, q.query)).slice(0, 2));
  }
  const pairs = new Set<string>();
  for (const shown of byQuery.values()) {
    for (const a of shown) for (const b of shown) {
      if (a === b || a.now < b.now || (a.now === b.now && a.page > b.page)) continue;
      const id = workId("consolidate", [a.page, b.page]);
      if (!pairs.has(id) && competing(a, b).length) { pairs.add(id); found.push(makeItem("consolidate", [a.page, b.page])); }
    }
  }
  return found;
}

/** Requests join the found work. A request for work already on the list becomes that item, with a name on it. */
export function allWork(found: WorkItem[], requests: WorkItem[]): WorkItem[] {
  const list = new Map(found.map((w) => [w.id, w]));
  for (const r of requests) list.set(r.id, { ...list.get(r.id), ...r });
  return [...list.values()];
}

export function evaluateAll(items: WorkItem[], d: Diagnosis, s: Settings, tried: Record<string, string> = {}): Evaluated[] {
  const owner = answerOwner(d);
  const done = items.map((i) => ({ ...evaluate(i, d, s, owner), tried: tried[i.id] }));
  for (const e of done) {
    if (e.value >= 0.5 && !e.tried) continue;
    const rival = e.type === "new" ? d.pages.find((p) => e.basis.startsWith(shortPage(p.page) + " "))?.page : e.pages[0];
    e.instead = done.filter((o) => o.id !== e.id && !o.tried && o.value >= 0.5 && o.pages.includes(rival ?? "")).sort((a, b) => b.value - a.value)[0]?.id;
  }
  return done;
}
