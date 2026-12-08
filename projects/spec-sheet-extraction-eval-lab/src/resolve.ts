import { casValid } from "./cas";

export interface Rec { id: string; name: string; cas: string | null; sizeMl: number | null; purity: number | null }
export interface Candidate { b: string; a: string | null; score: number; verdict: "match" | "review" | "none"; why: string[] }

export const FEED_A: Rec[] = [
  { id: "a1", name: "Acetone ACS reagent", cas: "67-64-1", sizeMl: 2500, purity: 99.5 },
  { id: "a2", name: "Methanol HPLC grade", cas: "67-56-1", sizeMl: 2500, purity: 99.9 },
  { id: "a3", name: "Ethanol absolute", cas: "64-17-5", sizeMl: 1000, purity: 99.9 },
  { id: "a4", name: "Toluene anhydrous", cas: "108-88-3", sizeMl: 2000, purity: 99.8 },
  { id: "a5", name: "Hydrochloric acid 37%", cas: null, sizeMl: 1000, purity: 37.0 },
  { id: "a6", name: "Dichloromethane", cas: "75-09-2", sizeMl: 1000, purity: 99.8 },
  { id: "a7", name: "Tris buffer 1 M", cas: null, sizeMl: 1000, purity: null },
  { id: "a8", name: "Acetone technical", cas: "67-64-1", sizeMl: 20000, purity: 99.0 },
  { id: "a9", name: "Sodium chloride", cas: "7647-14-5", sizeMl: null, purity: 99.5 },
  { id: "a10", name: "Isopropanol", cas: "67-63-0", sizeMl: 1000, purity: 99.9 },
];

export const FEED_B: Rec[] = [
  { id: "b1", name: "Aceton, ACS grade", cas: "67-64-1", sizeMl: 2500, purity: 99.5 },
  { id: "b2", name: "MeOH HPLC gradient", cas: "67-56-1", sizeMl: 2500, purity: 99.9 },
  { id: "b3", name: "Ethyl alcohol 200 proof", cas: "64-17-5", sizeMl: 1000, purity: 99.9 },
  { id: "b4", name: "Toluol anhydrous", cas: "108-88-3", sizeMl: 2000, purity: 99.8 },
  { id: "b5", name: "Hydrochloric acid fuming", cas: null, sizeMl: 1000, purity: 37.0 },
  { id: "b6", name: "Acetone 20 L drum", cas: "67-64-1", sizeMl: 20000, purity: 99.0 },
  { id: "b7", name: "Dichloromethane stabilized", cas: "75-09-2", sizeMl: 1000, purity: 99.8 },
  { id: "b8", name: "Tris buffer 1 M", cas: null, sizeMl: 1000, purity: null },
  { id: "b9", name: "Isopropanol", cas: "67-63-0", sizeMl: 5000, purity: 99.5 },
  { id: "b10", name: "Sodium chlorid", cas: "7647-14-5", sizeMl: null, purity: 99.5 },
  { id: "b11", name: "Hexane", cas: "110-54-3", sizeMl: 4000, purity: 98.0 },
];

export const GOLD_PAIRS: Record<string, string | null> = {
  b1: "a1", b2: "a2", b3: "a3", b4: "a4", b5: "a5", b6: "a8", b7: "a6", b8: "a7", b9: null, b10: "a9", b11: null,
};

const STOP = new Set(["grade", "reagent", "acs", "the", "technical", "drum", "stabilized", "gradient"]);
const tokens = (s: string) => new Set(s.toLowerCase().split(/[^a-z0-9]+/).filter((t) => t && !STOP.has(t)));

function jaccard(a: string, b: string): number {
  const x = tokens(a);
  const y = tokens(b);
  const inter = [...x].filter((t) => y.has(t)).length;
  const union = new Set([...x, ...y]).size;
  return union ? inter / union : 0;
}

export function score(a: Rec, b: Rec): { score: number; why: string[]; capped: boolean } {
  const why: string[] = [];
  let got = 0;
  let avail = 0;
  const add = (w: number, ok: number, label: string) => { avail += w; got += w * ok; why.push(`${label} ${ok >= 1 ? "agrees" : ok > 0 ? `partly (${ok.toFixed(2)})` : "differs"}`); };
  const casBoth = a.cas && b.cas && casValid(a.cas) && casValid(b.cas);
  if (casBoth) add(0.5, a.cas === b.cas ? 1 : 0, "CAS");
  else why.push("CAS missing on one side");
  if (a.sizeMl !== null && b.sizeMl !== null) add(0.25, a.sizeMl === b.sizeMl ? 1 : 0, "pack size");
  if (a.purity !== null && b.purity !== null) add(0.1, Math.abs(a.purity - b.purity) <= 0.1 ? 1 : 0, "purity");
  add(0.15, jaccard(a.name, b.name), "name");
  let s = avail ? got / avail : 0;
  const capped = !casBoth && s > 0.79;
  if (capped) { s = 0.79; why.push("no CAS to confirm: capped at review"); }
  return { score: Math.round(s * 100) / 100, why, capped };
}

export function resolve(feedA = FEED_A, feedB = FEED_B): Candidate[] {
  const out: Candidate[] = [];
  const taken = new Set<string>();
  const ranked = feedB.map((b) => {
    const cands = feedA
      .filter((a) => (a.cas && b.cas ? a.cas === b.cas : [...tokens(a.name)].some((t) => tokens(b.name).has(t))))
      .map((a) => ({ a, ...score(a, b) }))
      .sort((x, y) => y.score - x.score);
    return { b, best: cands[0] };
  });
  ranked.sort((x, y) => (y.best?.score ?? 0) - (x.best?.score ?? 0));
  for (const { b, best } of ranked) {
    if (!best || best.score < 0.5 || taken.has(best.a.id) && best.score >= 0.8) {
      out.push({ b: b.id, a: null, score: best?.score ?? 0, verdict: "none", why: best ? ["best candidate already taken or too weak"] : ["no candidate shares a CAS number or a name word"] });
      continue;
    }
    const verdict = best.score >= 0.8 ? "match" : "review";
    if (verdict === "match") taken.add(best.a.id);
    out.push({ b: b.id, a: best.a.id, score: best.score, verdict, why: best.why });
  }
  return out.sort((x, y) => Number(x.b.slice(1)) - Number(y.b.slice(1)));
}

export function resolveMetrics(cands = resolve()) {
  const auto = cands.filter((c) => c.verdict === "match");
  const correctAuto = auto.filter((c) => GOLD_PAIRS[c.b] === c.a).length;
  const goldPairs = Object.values(GOLD_PAIRS).filter(Boolean).length;
  const review = cands.filter((c) => c.verdict === "review");
  const reviewCorrect = review.filter((c) => GOLD_PAIRS[c.b] === c.a).length;
  return { autoMatches: auto.length, autoCorrect: correctAuto, goldPairs, reviewQueue: review.length, reviewCorrect, wrongAuto: auto.length - correctAuto };
}
