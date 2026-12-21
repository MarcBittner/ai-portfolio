import gate from "./gate.customer.json";
import { fixed, roundHalfEven } from "./round";
import { sortedPairs } from "./util";
import { diceRounded, type Tokens } from "./tokens";
import { MERGE, NO_MATCH, REVIEW, type Feats, type Listing, type Pair, type PairDecision, type Proposal, type Spec } from "./types";

export const FIELDS = ["email", "phone", "dob", "first", "last", "address"] as const;
const EXACT = ["email", "phone", "dob"];
const WEIGHTS: Record<string, number> = { email: 0.2, phone: 0.15, dob: 0.2, first: 0.15, last: 0.15, address: 0.15 };

export function features(x: Tokens, y: Tokens): Feats {
  return {
    email: x.email && y.email ? Number(x.email === y.email) : null,
    phone: x.phone && y.phone ? Number(x.phone === y.phone) : null,
    dob: x.dob.length && y.dob.length ? Number(x.dob.some((d) => y.dob.includes(d))) : null,
    first: diceRounded(x.first, y.first),
    last: diceRounded(x.last, y.last),
    address: x.addr && y.addr ? diceRounded(x.addr, y.addr) : null,
  };
}

export function score(f: Feats): number {
  let num = 0, den = 0;
  for (const [k, v] of Object.entries(f)) {
    if (v === null) continue;
    num += WEIGHTS[k] * v;
    den += WEIGHTS[k];
  }
  return roundHalfEven(num / den, 3);
}

export function decide(f: Feats): [PairDecision, string] {
  const e = f.email, p = f.phone, d = f.dob, fi = f.first as number, la = f.last as number;
  if (la >= 0.6 && fi < 0.5 && !e) return [NO_MATCH, "V2 same family name, different given name"];
  if (d === 0 && !e && !p) return [NO_MATCH, "V1 date of birth conflicts, nothing corroborates"];
  if (e === 1 && fi >= 0.6 && la >= 0.6) return [MERGE, "R1 shared email token + name"];
  if (p === 1 && d === 1 && la >= 0.6) return [MERGE, "R2 shared phone + date-of-birth token + surname"];
  if (p === 1 && fi >= 0.8 && la >= 0.8) return [MERGE, "R4 shared phone token + both names"];
  if (d === 1 && fi >= 0.8 && la >= 0.8) return [MERGE, "R3 date-of-birth token + both names"];
  if (score(f) >= 0.55 && (e === 1 || p === 1 || d === 1 || la >= 0.8)) return [REVIEW, "G1 partial agreement, needs a decision"];
  return [NO_MATCH, "N1 weak agreement"];
}

export function compare(x: Tokens, y: Tokens): Pair {
  const f = features(x, y);
  const [decision, rule] = decide(f);
  const [a, b] = x.id < y.id ? [x.id, y.id] : [y.id, x.id];
  return { a, b, feats: f, decision, rule, score: score(f) };
}

export function candidates(toks: Tokens[]): [number, number][] {
  const index = new Map<string, number[]>();
  toks.forEach((t, i) => {
    const keys = new Set([...[t.email, t.phone].filter((k): k is string => !!k), ...t.dob, ...t.lastBlocks]);
    for (const k of keys) {
      const ids = index.get(k);
      if (ids) ids.push(i); else index.set(k, [i]);
    }
  });
  const out: [number, number][] = [];
  for (const ids of index.values()) ids.forEach((i, n) => { for (const j of ids.slice(n + 1)) out.push([Math.min(i, j), Math.max(i, j)]); });
  return sortedPairs(out);
}

export function agreeing(pair: Pair): string[] {
  const out: string[] = [];
  for (const [k, v] of Object.entries(pair.feats)) {
    if (v === null) continue;
    if ((EXACT.includes(k) && v === 1) || (!EXACT.includes(k) && v >= 0.7)) out.push(k);
  }
  return out;
}

export function heuristic(pair: Pair): Proposal {
  const ag = agreeing(pair);
  const v = pair.score >= 0.72 && ag.some((k) => EXACT.includes(k)) ? "merge" : pair.score <= 0.6 ? "no_merge" : "unsure";
  return {
    verdict: v, fields: v === "merge" ? ag : [],
    reason: `score ${fixed(pair.score, 2)}; agreeing: ${ag.join(", ") || "none"}`,
    tier: "offline", label: "offline rule-based proposer",
  };
}

export function card(pair: Pair, x: Listing, y: Listing): string {
  const sim = (k: string) => {
    const v = pair.feats[k];
    if (v === null) return "missing";
    return EXACT.includes(k) ? (v === 1 ? "agree" : "differ") : fixed(v, 2);
  };
  const line = (tag: string, t: Listing) => `${tag}: ${t.mask.name} | ${t.mask.email} | ${t.mask.phone} | ${t.mask.dob}`;
  return [line("A", x), line("B", y), ...FIELDS.map((k) => `${k}: ${sim(k)}`)].join("\n");
}

export const CUSTOMER: Spec = {
  kind: "customer",
  sources: ["crm", "billing", "support"],
  priority: { crm: 0, billing: 1, support: 2 },
  goldenFields: ["name", "email", "phone", "dob", "address"],
  gate,
  system: `Are two masked person records the same person? JSON only: {"verdict":"merge|no_merge|unsure","fields":["supporting fields"],"reason":"max 12 words"}. Fields: ${FIELDS.join(", ")}. Use unsure only if the card is truly ambiguous.`,
  fields: FIELDS,
  card, agreeing, heuristic,
};
