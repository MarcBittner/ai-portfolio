import { BASELINE_MAPPING, FEEDS, FEED_LABEL, baselineRecords } from "./data";
import { dedupe } from "./canon";
import { heal } from "./heal";
import { CLASSES, ambiguousNewLots } from "./mutate";
import { Pipeline } from "./pipeline";
import { FeedId, Mapping } from "./types";

export type Outcome = "healed" | "abstained" | "wrong";
export interface EvalCase { feed: FeedId; cls: string; expected: "heal" | "abstain"; outcome: Outcome; pass: boolean; detail: string }
export interface EvalReport {
  cases: EvalCase[];
  perClass: { id: string; label: string; n: number; healed: number; abstained: number; wrong: number; pass: number }[];
  total: { n: number; healed: number; abstained: number; wrong: number; pass: number };
  dedupe: { vehicles: number; merged: number; falseMerges: number; missedMerges: number };
}

function same(a: Mapping, b: Mapping): string | null {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]) as Set<keyof Mapping>;
  for (const k of keys) {
    const x = a[k], y = b[k];
    if (!x || !y || x.path !== y.path || x.transform !== y.transform) {
      return `${k}: got ${x ? `${x.path}/${x.transform}` : "none"}, expected ${y ? `${y.path}/${y.transform}` : "none"}`;
    }
  }
  return null;
}

export async function runEval(): Promise<EvalReport> {
  const base = new Pipeline();
  const cases: EvalCase[] = [];
  for (const cls of CLASSES) {
    for (const feed of FEEDS) {
      const c = cls.run(feed, baselineRecords(feed), BASELINE_MAPPING[feed]);
      const out = await heal({ records: c.recs, current: BASELINE_MAPPING[feed], others: base.others(feed) });
      const expectAbstain = c.map === null;
      let outcome: Outcome; let detail = "";
      if (out.status === "abstain") outcome = "abstained";
      else {
        const diff = c.map ? same(out.mapping, c.map) : "healed a feed that has nothing to map";
        outcome = diff ? "wrong" : "healed";
        detail = diff ?? "";
      }
      const pass = expectAbstain ? outcome === "abstained" : outcome === "healed";
      cases.push({ feed, cls: cls.id, expected: expectAbstain ? "abstain" : "heal", outcome, pass, detail });
    }
  }
  const amb = ambiguousNewLots();
  const out = await heal({ records: amb.recs, current: BASELINE_MAPPING["venue-c"], others: base.others("venue-c") });
  const price = out.mapping.price;
  const guessed = out.status !== "abstain" && !!price;
  cases.push({
    feed: "venue-c", cls: "ambiguous", expected: "abstain", outcome: guessed ? "wrong" : "abstained", pass: !guessed,
    detail: guessed ? `guessed ${price!.path} without evidence` : "",
  });

  const labels = [...CLASSES.map((c) => ({ id: c.id, label: c.label })), { id: "ambiguous", label: "two unlabelled price columns, no overlap (code must abstain, model optional)" }];
  const perClass = labels.map(({ id, label }) => {
    const rows = cases.filter((c) => c.cls === id);
    const count = (o: Outcome) => rows.filter((r) => r.outcome === o).length;
    return { id, label, n: rows.length, healed: count("healed"), abstained: count("abstained"), wrong: count("wrong"), pass: rows.filter((r) => r.pass).length };
  });
  const sum = (k: "n" | "healed" | "abstained" | "wrong" | "pass") => perClass.reduce((a, c) => a + c[k], 0);

  const catalog = dedupe(FEEDS.flatMap((f) => base.feeds.get(f)!.listings));
  const offset: Record<FeedId, number> = { "auction-house-a": 1000, "dealer-b": 200, "venue-c": 300 };
  const idOf = (feed: FeedId, url: string) => Number(url.match(/(\d+)$/)![1]) - offset[feed];
  const urls = new Map(FEEDS.flatMap((f) => base.feeds.get(f)!.listings.map((l) => [`${f}:${l.lot_id}`, idOf(f, l.url)] as const)));
  const expectedMerged = new Set([...urls.values()]).size;
  const falseMerges = catalog.filter((m) => new Set(m.sources.map((s) => urls.get(`${s.feed}:${s.lot_id}`))).size > 1).length;
  return {
    cases, perClass,
    total: { n: sum("n"), healed: sum("healed"), abstained: sum("abstained"), wrong: sum("wrong"), pass: sum("pass") },
    dedupe: { vehicles: expectedMerged, merged: catalog.length, falseMerges, missedMerges: Math.max(catalog.length - expectedMerged, 0) },
  };
}

export const label = (f: FeedId) => FEED_LABEL[f];
