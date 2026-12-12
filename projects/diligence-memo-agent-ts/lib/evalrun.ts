import baseline from "./baseline.json";
import { BUNDLES, DEFAULT_TENANT, KEY } from "./corpus";
import { extractTerm, VARIANTS, verify } from "./extract";
import { Index } from "./retrieval";
import { BY_KEY } from "./terms";

export interface Row {
  type: string;
  terms: number;
  expected: number;
  tp: number;
  routed: number;
  fp: number;
  correct_abstain: number;
  retrieval_hit: number;
  recall: number | null;
  fp_rate: number;
}
export interface EvalResult {
  variant: string;
  rows: Row[];
  cases: { term: string; group: string; expected: string | null; got: string | null; status: string; outcome: string }[];
  slices: Record<"clean" | "scanned", { found: number; expected: number; recall: number | null }>;
  gate: { passed: boolean; problems: string[]; baseline_present: boolean };
}

const cache = new Map<string, EvalResult>();
const r3 = (x: number) => Math.round(x * 1000) / 1000;

export function gate(rows: Row[]): EvalResult["gate"] {
  const base = (baseline as unknown as { rows: Row[] }).rows;
  const by = new Map(base.map((b) => [b.type, b]));
  const problems: string[] = [];
  for (const r of rows) {
    const b = by.get(r.type);
    if (!b) continue;
    if ((r.recall ?? 0) < (b.recall ?? 0)) problems.push(`${r.type}: recall ${(b.recall ?? 0).toFixed(3)} -> ${(r.recall ?? 0).toFixed(3)}`);
    if (r.fp_rate > b.fp_rate) problems.push(`${r.type}: false-positive rate ${b.fp_rate.toFixed(3)} -> ${r.fp_rate.toFixed(3)}`);
  }
  return { passed: !problems.length && base.length > 0, problems, baseline_present: base.length > 0 };
}

export function runEval(variant = "full"): EvalResult {
  const hit = cache.get(variant);
  if (hit) return hit;
  const cfg = VARIANTS[variant];
  const index = new Index(BUNDLES[DEFAULT_TENANT](), cfg.ocrRepair);
  const group = (key: string) => {
    const k = KEY[key];
    return k.doc ? index.docs.get(k.doc)!.dtype : BY_KEY[key].evalType || BY_KEY[key].dtypes[0];
  };
  const groups = new Map<string, Omit<Row, "type" | "recall" | "fp_rate">>();
  const slices = { clean: [0, 0], scanned: [0, 0] };
  const cases: EvalResult["cases"] = [];
  for (const [key, k] of Object.entries(KEY)) {
    const name = group(key);
    if (!groups.has(name)) groups.set(name, { terms: 0, expected: 0, tp: 0, routed: 0, fp: 0, correct_abstain: 0, retrieval_hit: 0 });
    const g = groups.get(name)!;
    const c = extractTerm(index, BY_KEY[key], cfg);
    g.terms++;
    let found = c.status === "found";
    if (found && !verify(index, { doc: c.doc!, page: c.page!, start: c.start!, end: c.end!, quote: c.quote!, raw: c.quote! })) found = false;
    let outcome: "fp" | "correct_abstain" | "tp" | "routed";
    if (k.value === null) outcome = found ? "fp" : "correct_abstain";
    else {
      g.expected++;
      const scan = index.docs.get(k.doc!)!.pages[k.page! - 1].info.scan;
      const sl = slices[scan ? "scanned" : "clean"];
      sl[1]++;
      if (c.retrieved.some((x) => x.doc === k.doc && x.page === k.page)) g.retrieval_hit++;
      if (found && c.value === k.value && c.doc === k.doc && c.page === k.page) {
        outcome = "tp";
        sl[0]++;
      } else outcome = found ? "fp" : "routed";
    }
    g[outcome]++;
    cases.push({ term: key, group: name, expected: k.value, got: c.value, status: c.status, outcome });
  }
  const rows: Row[] = [...groups.entries()]
    .sort(([a], [b]) => (a < b ? -1 : 1))
    .map(([type, g]) => ({ type, ...g, recall: g.expected ? r3(g.tp / g.expected) : null, fp_rate: r3(g.fp / g.terms) }));
  const sl = (v: number[]) => ({ found: v[0], expected: v[1], recall: v[1] ? r3(v[0] / v[1]) : null });
  const res: EvalResult = { variant, rows, cases, slices: { clean: sl(slices.clean), scanned: sl(slices.scanned) }, gate: gate(rows) };
  cache.set(variant, res);
  return res;
}
