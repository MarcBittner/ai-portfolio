import { ctrAt, isBranded } from "./model";
import type { Curve, ExportRow, Settings, TrackerRow, WorkItem } from "./types";
import { defaults } from "./types";
import { makeItem } from "./work";

// Everything here is invented: the brand, its pages, the searches and every number.
const SITE = "bramblewell.example";
const SHOP = "shop.bramblewell.example";
const CURVE: Curve = { a: 0.28, b: 1.05, source: "default", bins: 0 };

type Side = [impressions: number, position: number, factor: number];
/** tracker: AI Overview before and now (n none, s shown, c cited), then ChatGPT, Perplexity, Gemini (y cited, n not). */
type Q = [query: string, before: Side | null, now: Side | null, tracker?: string];

const PAGES: [page: string, hidden: [number, number], queries: Q[]][] = [
  [`${SITE}/learn/intermittent-fasting-guide`, [2100, 1900], [
    ["intermittent fasting for beginners", [96000, 2.1, 1], [93000, 2.1, 0.66], "ns nnn"],
    ["16 8 fasting schedule", [41000, 1.9, 1.05], [40200, 2.0, 0.7], "ns nyn"],
    ["what breaks a fast", [38000, 3.2, 0.95], [37500, 3.1, 0.7], "ns nnn"],
  ]],
  [`${SITE}/learn/magnesium-deficiency-symptoms`, [1300, 1250], [
    ["signs of magnesium deficiency", [52000, 3.1, 1], [51500, 3.2, 0.66], "ns nnn"],
    ["low magnesium symptoms", [31000, 3.6, 1], [31400, 3.6, 0.7], "ns nny"],
  ]],
  [`${SITE}/learn/keto-food-list`, [1500, 1050], [
    ["keto food list", [74000, 3.0, 1], [73000, 5.3, 1], "nn"],
    ["what can you eat on keto", [36000, 3.8, 1], [35500, 6.1, 1], "nn"],
    ["keto shopping list", [18000, 2.6, 1.05], [17800, 4.4, 1.05], "nn"],
  ]],
  [`${SITE}/learn/insulin-resistance-signs`, [900, 700], [
    ["early signs of insulin resistance", [43000, 4.1, 1], [42500, 6.3, 0.98], "ss nnn"],
    ["insulin resistance belly", [22000, 3.7, 1], [22400, 5.2, 1], "nn"],
  ]],
  [`${SITE}/learn/electrolytes-on-keto`, [600, 640], [
    ["electrolytes on keto", [24000, 3.2, 1], [24500, 5.6, 1], "nn"],
    ["how much sodium on keto", [15000, 4.0, 1], [15100, 4.1, 1], "cc yyn"],
    ["keto electrolyte drink", [11000, 4.0, 1], [11600, 7.4, 1], "nn"],
  ]],
  [`${SITE}/learn/keto-electrolyte-drink-recipe`, [300, 310], [
    ["keto electrolyte drink", [6200, 9.4, 1], [10900, 8.8, 1], "nn"],
    ["electrolytes on keto", [5200, 12.1, 1], [14000, 9.7, 1], "nn"],
  ]],
  [`${SITE}/learn/keto-flu`, [420, 400], [
    ["keto flu", [33000, 2.8, 1], [32600, 2.8, 1], "cc yyy"],
    ["how long does keto flu last", [17000, 2.2, 1], [16700, 2.2, 1], "cc yyn"],
  ]],
  [`${SITE}/learn/apple-cider-vinegar-benefits`, [800, 500], [
    ["apple cider vinegar benefits", [88000, 5.2, 1], [61000, 5.2, 1], "ss nnn"],
    ["apple cider vinegar before bed", [21000, 3.9, 1], [15000, 3.9, 1], "nn"],
  ]],
  [`${SITE}/learn/low-carb-vegetables`, [510, 520], [
    ["low carb vegetables", [39000, 3.4, 1], [39400, 3.4, 1], "nn"],
    ["vegetables low in carbs list", [14000, 4.6, 1], [13900, 4.6, 1]],
  ]],
  [`${SITE}/learn/potassium-rich-foods`, [430, 430], [
    ["foods high in potassium", [47000, 7.2, 1], [47500, 7.2, 0.62], "nn"],
    ["potassium rich foods list", [16000, 6.1, 1], [16100, 6.0, 0.66], "nn"],
  ]],
  [`${SITE}/learn/vitamin-d3-and-k2`, [380, 390], [
    ["why take vitamin d3 with k2", [27000, 2.4, 1], [27500, 2.4, 1], "ss yyn"],
    ["d3 and k2 benefits", [19000, 3.3, 1], [19100, 3.3, 1], "nn"],
  ]],
  [`${SITE}/learn/bloating-after-eating`, [350, 340], [
    ["bloating after eating", [58000, 8.3, 1], [57500, 8.4, 1], "cc nyy"],
    ["foods that cause bloating", [23000, 5.4, 1], [23300, 5.3, 1], "nn"],
  ]],
  [`${SITE}/learn/zinc-foods`, [210, 205], [
    ["foods high in zinc", [29000, 5.1, 1], [28800, 5.1, 1], "nn"],
    ["zinc rich foods for vegetarians", [8000, 3.8, 1], [8100, 3.8, 0.7], "nn"],
  ]],
  [`${SITE}/learn/cortisol-and-belly-fat`, [260, 270], [
    ["cortisol belly", [36000, 6.4, 1], [38000, 6.3, 1], "nn"],
    ["how to lower cortisol", [44000, 9.1, 1], [45000, 9.2, 1], "nn"],
  ]],
  [`${SITE}/learn/omega-3-foods`, [150, 150], [
    ["omega 3 foods", [21000, 6.6, 1], [21200, 6.6, 1], "nn"],
    ["plant sources of omega 3", [6500, 4.2, 1], [6400, 4.2, 0.72], "nn"],
  ]],
  [`${SITE}/learn/bone-broth-fasting`, [140, 140], [
    ["does bone broth break a fast", [12500, 2.7, 1], [12400, 2.7, 0.76], "nn"],
  ]],
  [`${SHOP}/collections/electrolytes`, [90, 0], [
    ["electrolyte powder no sugar", [9200, 4.2, 1], null, "nn"],
    ["sugar free electrolytes", [7400, 5.0, 1], null],
  ]],
  [`${SHOP}/products/electrolyte-powder`, [160, 175], [
    ["electrolyte powder", [21000, 7.1, 1], [21400, 7.1, 1], "nn"],
    ["keto electrolyte powder", [6800, 3.3, 1], [6900, 3.3, 1], "nn nyn"],
  ]],
  [`${SHOP}/products/magnesium-glycinate`, [120, 110], [
    ["magnesium glycinate", [26000, 8.2, 1], [26300, 8.1, 0.58], "nn"],
    ["magnesium glycinate for sleep", [9800, 5.1, 1], [9900, 5.0, 0.55], "nn nnn"],
  ]],
  [`${SHOP}/products/vitamin-d3-k2`, [80, 85], [
    ["vitamin d3 k2 supplement", [11500, 6.2, 1], [11600, 6.2, 1], "nn"],
    ["d3 k2 drops", [5200, 4.7, 1], [5300, 4.7, 1]],
  ]],
  [`${SHOP}/products/potassium-citrate`, [40, 40], [
    ["potassium citrate powder", [7200, 5.6, 1], [7300, 5.6, 1], "nn"],
  ]],
  [`${SHOP}/products/zinc-picolinate`, [30, 30], [
    ["zinc picolinate", [9400, 9.0, 1], [9300, 9.1, 1], "nn"],
  ]],
  [`${SHOP}/collections/sleep-support`, [35, 35], [
    ["natural sleep supplements", [8800, 7.4, 1], [8700, 7.5, 1], "ss nnn"],
  ]],
];

const BRANDED: [string, string, number, number, number][] = [
  [`${SITE}/`, "bramblewell", 41000, 44500, 0.52],
  [`${SITE}/`, "bramble well", 5200, 5600, 0.44],
  [`${SITE}/learn/electrolytes-on-keto`, "bramblewell electrolyte video", 1900, 45000, 0.41],
  [`${SITE}/learn/keto-electrolyte-drink-recipe`, "bramblewell electrolyte recipe", 2400, 17800, 0.47],
  [`${SITE}/learn/intermittent-fasting-guide`, "bramblewell fasting", 9800, 10100, 0.45],
  [`${SHOP}/products/electrolyte-powder`, "bramblewell electrolyte powder", 3100, 7900, 0.38],
  [`${SHOP}/products/magnesium-glycinate`, "bramblewell magnesium", 4300, 4500, 0.4],
];

const cell = (page: string, query: string, [impressions, position, factor]: Side): ExportRow => ({
  page, query, impressions, position, clicks: Math.round(impressions * ctrAt(CURVE, position) * factor),
});

function rows(side: "before" | "now"): ExportRow[] {
  const at = side === "before" ? 0 : 1;
  const open = PAGES.flatMap(([page, hidden, queries]) => [
    ...queries.flatMap((q) => (q[at + 1] ? [cell(page, q[0], q[at + 1] as Side)] : [])),
    ...(hidden[at] ? [{ page, query: "", clicks: hidden[at], impressions: hidden[at] * 22, position: 7.5 }] : []),
  ]);
  return [...open, ...BRANDED.map(([page, query, before, now, rate]) => {
    const impressions = at ? now : before;
    return { page, query, impressions, clicks: Math.round(impressions * rate), position: 1.1 };
  })];
}

const MARK = { n: "none", s: "shown", c: "cited" } as const;
function tracker(): TrackerRow[] {
  const list = new Map<string, TrackerRow>();
  for (const [, , queries] of PAGES) for (const [query, , , code] of queries) {
    if (!code) continue;
    const [aio, chat] = code.split(" ");
    const said = (i: number) => (chat ? chat[i] === "y" : null);
    list.set(query, { query, before: MARK[aio[0] as "n"], now: MARK[aio[1] as "n"], chatgpt: said(0), perplexity: said(1), gemini: said(2) });
  }
  return [...list.values()];
}

const quoted = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
export const exportCsv = (list: ExportRow[]) =>
  ["page,query,clicks,impressions,position", ...list.map((r) => [quoted(r.page), quoted(r.query), Math.round(r.clicks), Math.round(r.impressions), +r.position.toFixed(2)].join(","))].join("\n");
export const trackerCsv = (list: TrackerRow[]) => {
  const said = (v: boolean | null) => (v === null ? "" : v ? "cited" : "not cited");
  return ["query,aio_before,aio_now,chatgpt,perplexity,gemini", ...list.map((t) => [quoted(t.query), t.before, t.now, said(t.chatgpt), said(t.perplexity), said(t.gemini)].join(","))].join("\n");
};

export const sampleText = {
  prev: exportCsv(rows("before")),
  cur: exportCsv(rows("now")),
  tracker: trackerCsv(tracker()),
  revenue: `page,sessions,revenue
${SHOP}/products/electrolyte-powder,2650,5380
${SHOP}/products/magnesium-glycinate,1420,3070
${SHOP}/products/vitamin-d3-k2,910,1560
${SHOP}/products/potassium-citrate,330,420
${SHOP}/products/zinc-picolinate,260,390
${SHOP}/collections/electrolytes,1010,2120
${SHOP}/collections/sleep-support,280,350`,
};

export const sampleSettings: Settings = {
  ...defaults,
  brandTerms: ["bramblewell", "bramble well"],
  pushes: [{ date: "2026-11-09", channel: "YouTube", topic: "electrolyte" }],
  prevLabel: "5 Oct to 1 Nov 2026",
  curLabel: "2 to 29 Nov 2026",
  launchBy: "2026-12-11",
};

export const sampleRequests: WorkItem[] = [
  makeItem("snippet", [`${SHOP}/products/magnesium-glycinate`], { source: "request", requester: "Shop team", wording: "Cures insomnia and lowers high blood pressure" }),
  makeItem("technical", [`${SITE}/learn/low-carb-vegetables`], { source: "request", requester: "Development" }),
  makeItem("new", [`${SITE}/learn/how-to-reverse-type-2-diabetes`], { source: "request", requester: "Content team", title: "New page: reversing type 2 diabetes", wording: "How to reverse type 2 diabetes with fasting", searches: 60000 }),
  makeItem("new", [`${SITE}/learn/electrolyte-timing`], { source: "request", requester: "Video team", title: "New page: electrolyte timing", wording: "when to take electrolytes", searches: 22000 }),
];

/** The request the walk-through offers first: a rewrite of the page with the largest loss. */
export const exampleRequest = { type: "refresh" as const, page: `${SITE}/learn/intermittent-fasting-guide`, requester: "Leadership", wording: "" };

const STUBBORN = `${SITE}/learn/keto-food-list`;
const UNMOVED = `${SITE}/learn/insulin-resistance-signs`;
const spread = (page: string) => ([...page].reduce((t, ch) => (t * 31 + ch.charCodeAt(0)) % 997, 7) / 997 - 0.5) * 0.08;

/** Invented exports for the weeks after launch: New Year demand lifts every page, and most of the work does its job. */
export function sampleAfter(prev: ExportRow[], cur: ExportRow[], marks: TrackerRow[], shipped: WorkItem[]): { cur: ExportRow[]; tracker: TrackerRow[] } {
  const on = (page: string) => shipped.find((w) => w.pages.includes(page) && !(w.type === "refresh" && page === STUBBORN));
  const plain = new Set(marks.filter((t) => t.now !== "none").map((t) => t.query));
  const branded = (q: string) => isBranded(q, sampleSettings.brandTerms);
  const back = shipped.filter((w) => w.type === "restore").flatMap((w) => prev.filter((r) => w.pages.includes(r.page) && !cur.some((c) => c.page === r.page)));
  const seen = [...cur, ...back.map((r) => ({ ...r, clicks: r.clicks * 0.9 }))];
  const after = seen.flatMap((r) => {
    const work = on(r.page);
    const drift = 1.3 + spread(r.page);
    let { clicks, impressions, position } = r;
    if (r.query && branded(r.query)) return [{ ...r, clicks: Math.round(clicks * 0.9), impressions: Math.round(impressions * 0.9) }];
    if (work && r.query) {
      const old = prev.find((p) => p.page === r.page && p.query === r.query);
      if (work.type === "consolidate" && r.page === work.pages[1]) return [];
      const to = work.type === "refresh" && old ? r.position - (r.position - Math.min(old.position, r.position)) * 0.45
        : work.type === "consolidate" ? Math.max(1, r.position - 1.6) : position;
      clicks *= ctrAt(CURVE, to) / ctrAt(CURVE, position);
      position = to;
      if (work.type === "snippet" && !plain.has(r.query)) clicks = Math.max(clicks, impressions * ctrAt(CURVE, position) * 0.88);
      if (work.type === "cite" && r.page !== UNMOVED) clicks *= 1.09;
    }
    return [{ ...r, clicks: Math.round(clicks * drift), impressions: Math.round(impressions * drift), position }];
  });
  for (const w of shipped.filter((x) => x.type === "new")) {
    const impressions = Math.round((w.searches ?? 0) * 0.6);
    after.push({ page: w.pages[0], query: w.wording.toLowerCase(), impressions, position: 11, clicks: Math.round(impressions * ctrAt(CURVE, 11)) });
  }
  let turn = 0;
  const cited = new Set(shipped.filter((w) => w.type === "cite" && w.pages[0] !== UNMOVED).flatMap((w) => cur.filter((r) => w.pages.includes(r.page)).map((r) => r.query)));
  const next = marks.map((t) => {
    if (!cited.has(t.query)) return t;
    const win = (v: boolean | null) => (v === false ? turn++ % 4 === 0 : v);
    return { ...t, now: t.now === "shown" && turn++ % 4 === 0 ? ("cited" as const) : t.now, chatgpt: win(t.chatgpt), perplexity: win(t.perplexity), gemini: win(t.gemini) };
  });
  return { cur: after, tracker: next };
}
