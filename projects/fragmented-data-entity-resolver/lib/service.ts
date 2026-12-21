import { propose as askModel } from "./engine/ai";
import { aiScorecard, decideEntry, entities, queue, recordsView, run, transfers, view } from "./engine/engine";
import { runEval } from "./engine/evaluate";
import { pairKey } from "./engine/pyfmt";
import { REVIEW, type Kind, type Pair, type State, type World } from "./engine/types";
import { anyModel } from "./engine/ai";
import type { Store } from "./store";

export const VERSION = "0.2.0";

export class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export function parseKind(v: string | null): Kind {
  if (v === null) return "sports";
  if (v === "sports" || v === "customer") return v;
  throw new HttpError(404, "unknown dataset");
}

export function parsePair(body: unknown): { a: string; b: string } {
  const o = body as Record<string, unknown> | null;
  if (!o || typeof o.a !== "string" || typeof o.b !== "string") throw new HttpError(422, "a and b are required");
  return { a: o.a, b: o.b };
}

function greyPair(w: World, a: string, b: string): Pair {
  const [x, y] = a < b ? [a, b] : [b, a];
  const p = w.pairs.get(pairKey(x, y));
  if (!p || p.decision !== REVIEW) throw new HttpError(404, "not a grey-zone pair");
  return p;
}

export function status() {
  const model = anyModel();
  return { gateway: model, version: VERSION, proposer: model ? "AI model with offline fallback" : "offline rule-based proposer" };
}

const evalCache = new WeakMap<World, ReturnType<typeof runEval>>();

export const read = {
  records: (w: World) => recordsView(w),
  run: (w: World, s: State) => run(w, s),
  transfers: (w: World, s: State) => transfers(w, s),
  entities: (w: World, s: State) => entities(w, s),
  queue: (w: World, s: State) => queue(w, s),
  audit: (_w: World, s: State) => s.audit,
  eval: (w: World, s: State) => {
    let r = evalCache.get(w);
    if (!r) { r = runEval(w); evalCache.set(w, r); }
    return { ...r, live_proposals: aiScorecard(w, s) };
  },
};

export async function propose(w: World, store: Store, kind: Kind, vid: string, a: string, b: string) {
  const p = greyPair(w, a, b);
  const prop = await askModel(p, w.toks.get(p.a)!, w.toks.get(p.b)!, w.spec, vid);
  await store.propose(kind, pairKey(p.a, p.b), prop);
  return view(w, await store.load(kind), p);
}

export async function decide(w: World, store: Store, kind: Kind, a: string, b: string, verdict: string) {
  const p = greyPair(w, a, b);
  if (verdict !== "merge" && verdict !== "no_merge") throw new HttpError(422, "verdict must be merge or no_merge");
  const before = await store.load(kind);
  try {
    await store.decide(kind, pairKey(p.a, p.b), verdict, decideEntry(w, before, p, verdict));
  } catch (e) {
    throw new HttpError(409, e instanceof Error ? e.message : "could not record the decision");
  }
  return view(w, await store.load(kind), p);
}
