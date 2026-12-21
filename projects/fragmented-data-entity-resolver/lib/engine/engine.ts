import * as customer from "./customer";
import * as sports from "./sports";
import { bitCount, tokenize, type Tokens } from "./tokens";
import { cmp, pairKey } from "./util";
import {
  MERGE, NO_MATCH, REVIEW, type Athlete, type AuditEntry, type BaseRec, type Customer, type CustomerRow, type LinkerView, type Pair, type Proposal,
  type Spec, type SportsRow, type State, type World,
} from "./types";

export class UnionFind {
  private p = new Map<string, string>();
  constructor(items: string[]) { for (const i of items) this.p.set(i, i); }
  find(i: string): string {
    let x = i;
    while (this.p.get(x) !== x) {
      const up = this.p.get(this.p.get(x)!)!;
      this.p.set(x, up);
      x = up;
    }
    return x;
  }
  union(a: string, b: string) { this.p.set(this.find(a), this.find(b)); }
}

export function clusters(ids: string[], merges: Iterable<[string, string]>): string[][] {
  const uf = new UnionFind(ids);
  for (const [a, b] of merges) uf.union(a, b);
  const out = new Map<string, string[]>();
  for (const i of ids) {
    const r = uf.find(i);
    if (out.has(r)) out.get(r)!.push(i); else out.set(r, [i]);
  }
  return [...out.values()].map((v) => v.sort(cmp)).sort((x, y) => cmp(x[0], y[0]));
}

export const pairsIn = (cl: string[][]): Set<string> => {
  const out = new Set<string>();
  for (const c of cl) c.forEach((a, i) => { for (const b of c.slice(i + 1)) out.add(pairKey(a, b)); });
  return out;
};

export const split = (k: string): [string, string] => k.split("|") as [string, string];

export function trueKeys(records: BaseRec[], entityOf: Map<string, string>): Set<string> {
  const by = new Map<string, string[]>();
  for (const r of records) {
    const e = entityOf.get(r.id)!;
    if (by.has(e)) by.get(e)!.push(r.id); else by.set(e, [r.id]);
  }
  const out = new Set<string>();
  for (const ids of by.values()) {
    ids.sort(cmp);
    ids.forEach((a, i) => { for (const b of ids.slice(i + 1)) out.add(pairKey(a, b)); });
  }
  return out;
}

export function buildWorld(spec: Spec, records: BaseRec[], entityOf: Map<string, string>, trapOf: Map<string, string>): World {
  const raw = new Map(records.map((r) => [r.id, r]));
  const toks = new Map<string, { id: string; source: string; mask: Record<string, string> }>();
  const pairs = new Map<string, Pair>();
  let linker: Map<string, LinkerView> | null = null;
  let nCandidates: number;
  if (spec.kind === "customer") {
    const order: Tokens[] = (records as Customer[]).map(tokenize);
    order.forEach((t) => toks.set(t.id, t));
    linker = new Map(order.map((t) => [t.id, {
      email: t.email && t.email.slice(0, 10), phone: t.phone && t.phone.slice(0, 10), dob: t.dob.map((x) => x.slice(0, 10)).sort(cmp),
      name_bits: bitCount(t.first) + bitCount(t.last), addr_bits: bitCount(t.addr),
    }]));
    const cand = customer.candidates(order);
    nCandidates = cand.length;
    for (const [i, j] of cand) {
      const p = customer.compare(order[i], order[j]);
      pairs.set(pairKey(p.a, p.b), p);
    }
  } else {
    const recs = records as Athlete[];
    recs.forEach((r) => toks.set(r.id, sports.listing(r)));
    const cand = sports.candidates(recs);
    nCandidates = cand.length;
    for (const [i, j] of cand) {
      const p = sports.compare(recs[i], recs[j]);
      pairs.set(pairKey(p.a, p.b), p);
    }
  }
  return { spec, records, raw, toks, linker, pairs, nCandidates, truth: trueKeys(records, entityOf), trapOf, entityOf };
}

export function byDecision(w: World, d: string): Pair[] {
  return [...w.pairs.values()].filter((p) => p.decision === d).sort((p, q) => q.score - p.score || cmp(p.a, q.a) || cmp(p.b, q.b));
}

export function merges(w: World, st: State): Set<string> {
  const m = new Set<string>();
  for (const p of w.pairs.values()) if (p.decision === MERGE) m.add(pairKey(p.a, p.b));
  for (const [k, v] of st.decisions) if (v === "merge") m.add(k);
  return m;
}

export function proposalFor(w: World, st: State, p: Pair): Proposal {
  return st.proposals.get(pairKey(p.a, p.b)) ?? w.spec.heuristic(p);
}

export function decideEntry(w: World, st: State, p: Pair, verdict: string, who = "reviewer"): AuditEntry {
  const prop = proposalFor(w, st, p);
  return {
    t: new Date().toISOString().slice(11, 19), pair: [p.a, p.b], verdict, who, proposal: prop.verdict, proposal_label: prop.label,
    overrode_proposal: (prop.verdict === "merge" || prop.verdict === "no_merge") && prop.verdict !== verdict,
  };
}

export function entities(w: World, st: State) {
  const ids = w.records.map((r) => r.id);
  const ms = merges(w, st);
  const msPairs = [...ms].map(split);
  const prio = w.spec.priority;
  return clusters(ids, msPairs).map((c) => {
    const inC = new Set(c);
    const members = [...c].sort((x, y) => prio[w.toks.get(x)!.source] - prio[w.toks.get(y)!.source] || cmp(x, y));
    const golden: Record<string, { value: string; from: string; source: string }> = {};
    for (const field of w.spec.goldenFields) {
      for (const i of members) {
        const v = w.toks.get(i)!.mask[field];
        if (v !== "-") { golden[field] = { value: v, from: i, source: w.toks.get(i)!.source }; break; }
      }
    }
    const links = [...w.pairs.values()]
      .filter((p) => inC.has(p.a) && inC.has(p.b) && ms.has(pairKey(p.a, p.b)))
      .sort((p, q) => cmp(p.a, q.a) || cmp(p.b, q.b))
      .map((p) => ({ pair: [p.a, p.b], rule: p.decision === MERGE ? p.rule : "human review", via: p.decision === MERGE ? "rule" : "reviewer" }));
    return {
      id: `ENT-${members[0]}`, size: c.length, records: members,
      sources: [...new Set(c.map((i) => w.toks.get(i)!.source))].sort((x, y) => prio[x] - prio[y]),
      golden, links,
    };
  });
}

export function view(w: World, st: State, p: Pair) {
  const live = st.proposals.has(pairKey(p.a, p.b));
  return {
    a: p.a, b: p.b, score: p.score, rule: p.rule, feats: p.feats,
    mask: { a: w.toks.get(p.a)!.mask, b: w.toks.get(p.b)!.mask },
    src: [w.toks.get(p.a)!.source, w.toks.get(p.b)!.source],
    proposal: proposalFor(w, st, p),
    proposal_live: live,
    decision: st.decisions.get(pairKey(p.a, p.b)) ?? null,
  };
}

export const queue = (w: World, st: State) => byDecision(w, REVIEW).map((p) => view(w, st, p));

export function aiScorecard(w: World, st: State) {
  const rows = [...st.proposals].filter(([k]) => w.pairs.has(k));
  const decided = rows.filter(([, v]) => v.verdict === "merge" || v.verdict === "no_merge");
  const right = decided.filter(([k, v]) => (v.verdict === "merge") === w.truth.has(k)).length;
  return {
    asked: rows.length, committed: decided.length, correct: right, unsure: rows.length - decided.length,
    tiers: [...new Set(rows.map(([, v]) => v.tier))].sort(cmp),
  };
}

export function run(w: World, st: State) {
  const n = w.records.length;
  return {
    records: n,
    sources: Object.fromEntries(w.spec.sources.map((s) => [s, w.records.filter((r) => r.source === s).length])),
    all_pairs: (n * (n - 1)) / 2, candidates: w.nCandidates,
    merged_by_rule: byDecision(w, MERGE).length, review: byDecision(w, REVIEW).length, rejected: byDecision(w, NO_MATCH).length,
    entities: entities(w, st).length,
  };
}

export function transfers(w: World, st: State) {
  const ms = merges(w, st);
  const waiting = new Map<string, number>();
  for (const p of byDecision(w, REVIEW)) {
    if (!st.decisions.has(pairKey(p.a, p.b))) for (const i of [p.a, p.b]) waiting.set(i, (waiting.get(i) ?? 0) + 1);
  }
  const rank: Record<string, number> = { conflict: 0, landed: 1, review: 2, open: 3 };
  const out = [];
  for (const ids of clusters(w.records.map((r) => r.id), [...ms].map(split))) {
    const inC = new Set(ids);
    const rows = Object.fromEntries(sports.SPORTS.sources.map((s) => [s, ids.map((i) => w.raw.get(i) as Athlete).filter((r) => r.source === s)]));
    if (!rows.portal.length) continue;
    const entry = rows.portal[0];
    const landed = [...new Set(rows.roster.map((r) => r.school))].sort(cmp);
    const how = [...w.pairs.entries()]
      .filter(([k, p]) => ms.has(k) && inC.has(p.a) && inC.has(p.b))
      .map(([, p]) => (p.decision === MERGE ? p.rule : "approved by a reviewer"));
    const state = landed.length > 1 ? "conflict" : landed.length ? "landed" : waiting.get(entry.id) ? "review" : "open";
    out.push({
      id: entry.id, name: `${entry.first} ${entry.last}`, sport: entry.sport, position: entry.position, class: entry.cls,
      entered: entry.date, from: entry.school, to: landed, juco: rows.juco.map((r) => r.school), state, records: ids,
      how: [...new Set(how)].sort(cmp),
    });
  }
  return out.sort((a, b) => rank[a.state] - rank[b.state] || cmp(a.name, b.name));
}

export function recordsView(w: World): SportsRow[] | CustomerRow[] {
  if (w.spec.kind === "sports") return (w.records as Athlete[]).map((r) => ({ raw: { ...r, height: sports.feet(r.height) } }));
  return (w.records as Customer[]).map((r) => ({ raw: r, linker: w.linker!.get(r.id)! }));
}
