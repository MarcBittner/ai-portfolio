import { check, fromBarcode, type Check, type CheckName, type Listing, type Recipe, type Sku } from "./checks";

export type Rule = { on: CheckName[]; missing: "person" | "pass" };
export type Team = { limit: number; perDay: number; minutes: number; hours: number };
export type Measured = { total: number; alone: number; wrong: number; units: number };
export type Decision = { alone: boolean; recipe: Recipe | null; because: (CheckName | "barcode")[] };

/* What the checks say does not depend on the rule, so changing the rule does not read 800 titles again. */
const known = new WeakMap<Listing, { recipe: Recipe | null; checks: Check[] }>();

function look(l: Listing, skus: Sku[]) {
  let got = known.get(l);
  if (!got) {
    const recipe = fromBarcode(l, skus);
    known.set(l, (got = { recipe, checks: recipe ? check(l, recipe, skus) : [] }));
  }
  return got;
}

export function decide(l: Listing, skus: Sku[], rule: Rule): Decision {
  const { recipe, checks } = look(l, skus);
  if (!recipe) return { alone: false, recipe, because: ["barcode"] };
  const because = checks
    .filter((c) => rule.on.includes(c.name) && (c.state === "against" || (c.state === "silent" && rule.missing === "person")))
    .map((c) => c.name);
  return { alone: !because.length, recipe, because };
}

/** Units off for one sale: too many of one SKU and too few of another both count. */
export function unitsOff(link: Recipe, truth: Recipe): number {
  return [...new Set([...Object.keys(link), ...Object.keys(truth)])].reduce((sum, id) => sum + Math.abs((link[id] ?? 0) - (truth[id] ?? 0)), 0);
}

export function wrongLinks(audit: Listing[], skus: Sku[], rule: Rule) {
  return audit.flatMap((l) => {
    const d = decide(l, skus, rule);
    const off = d.alone ? unitsOff(d.recipe!, l.truth!) : 0;
    return off ? [{ listing: l, recipe: d.recipe!, units: off * l.sold }] : [];
  }).sort((a, b) => b.units - a.units);
}

export function measure(audit: Listing[], skus: Sku[], rule: Rule): Measured {
  const wrong = wrongLinks(audit, skus, rule);
  return { total: audit.length, alone: audit.filter((l) => decide(l, skus, rule).alone).length, wrong: wrong.length, units: wrong.reduce((a, w) => a + w.units, 0) };
}

/** Chance of at most k wrong in n when the true rate is p. */
function atMost(k: number, n: number, p: number): number {
  if (p <= 0) return 1;
  if (p >= 1) return k >= n ? 1 : 0;
  let term = n * Math.log1p(-p), sum = Math.exp(term);
  for (let i = 1; i <= k; i++) {
    term += Math.log((n - i + 1) / i) + Math.log(p) - Math.log1p(-p);
    sum += Math.exp(term);
  }
  return Math.min(1, sum);
}

/** Highest true rate that still fits what was seen, 95% sure (exact binomial, one side). */
export function upperBound(wrong: number, n: number): number {
  if (!n || wrong >= n) return 1;
  let lo = 0, hi = 1;
  for (let i = 0; i < 50; i++) {
    const mid = (lo + hi) / 2;
    if (atMost(wrong, n, mid) > 0.05) lo = mid; else hi = mid;
  }
  return hi;
}

/** Fewest wrong links in n that a true rate at the limit gives less than 5% of the time. */
export function killAt(n: number, limit: number): number {
  let k = 1;
  while (1 - atMost(k - 1, n, limit) >= 0.05) k++;
  return k;
}

/** Links to open once the rule is on. A slow merchant needs longer than a week to make them. */
export const STOP_SAMPLE = 200;
export type Advice = { code: "off" | "useless" | "unproven" | "overload" | "on"; rate: number; upper: number; reviews: number; hours: number; more: number; kill: number; day: number };

export function advise(m: Measured, t: Team): Advice {
  const limit = t.limit / 100, rate = m.alone ? m.wrong / m.alone : 0, upper = upperBound(m.wrong, m.alone);
  const reviews = t.perDay * (1 - m.alone / m.total), hours = (reviews * t.minutes) / 60;
  const day = Math.max(7, Math.ceil(STOP_SAMPLE / Math.max(1e-6, t.perDay - reviews)));
  let n = m.alone;
  if (upper > limit) {
    let enough = Math.max(1, n);
    while (upperBound(m.wrong, enough) > limit) enough *= 2;
    while (enough - n > 1) {
      const mid = Math.floor((n + enough) / 2);
      if (upperBound(m.wrong, mid) > limit) n = mid; else enough = mid;
    }
    n = enough;
  }
  const code = !m.alone ? "useless" : rate > limit ? "off" : upper > limit ? "unproven" : hours > t.hours ? "overload" : "on";
  return { code, rate, upper, reviews, hours, more: n - m.alone, kill: killAt(STOP_SAMPLE, limit), day };
}

/** What one check does, given the others: wrong links only it stops, and listings only it sends to a person. */
export function worth(audit: Listing[], skus: Sku[], rule: Rule, name: CheckName): { stops: number; sends: number } {
  const others = rule.on.filter((c) => c !== name);
  const without = measure(audit, skus, { ...rule, on: others }), withIt = measure(audit, skus, { ...rule, on: [...others, name] });
  return { stops: without.wrong - withIt.wrong, sends: without.alone - withIt.alone };
}
