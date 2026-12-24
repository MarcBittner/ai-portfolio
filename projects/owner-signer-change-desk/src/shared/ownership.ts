import { BUSINESS, nameOf, partyById, type Application, type Holding } from "./model";

/** An exact share: n / 10000^k. Floating point would put some people on the wrong side of 25%. */
interface Share {
  n: bigint;
  k: number;
}
const TEN_K = 10_000n;
const ZERO: Share = { n: 0n, k: 0 };
const times = (s: Share, bps: number): Share => ({ n: s.n * BigInt(bps), k: s.k + 1 });
const plus = (a: Share, b: Share): Share => {
  const k = Math.max(a.k, b.k);
  return { n: a.n * TEN_K ** BigInt(k - a.k) + b.n * TEN_K ** BigInt(k - b.k), k };
};
const atLeast = (s: Share, bps: number) => s.n * TEN_K >= BigInt(bps) * TEN_K ** BigInt(s.k);
/** Cut, never rounded, so 24.999% is not shown as 25%. */
const toBps = (s: Share) => Number((s.n * TEN_K) / TEN_K ** BigInt(s.k));

export const showBps = (bps: number) => `${(bps / 100).toFixed(2).replace(/\.?0+$/, "")}%`;
const show = (s: Share) => {
  const bps = toBps(s);
  return bps === 0 && s.n > 0n ? "under 0.01%" : showBps(bps);
};

export interface TracedPerson {
  id: string;
  name: string;
  percent: string;
  qualifies: boolean;
  because: string;
}
export interface TableRow {
  owner: string;
  of: string;
  depth: number;
  bps: number;
  /** Share of the applying business that this row carries. */
  effective: string;
  /** The entity's own owners are listed at its first appearance only. */
  repeated: boolean;
}
export interface Trace {
  people: TracedPerson[];
  rows: TableRow[];
  untraced: { node: string; percent: string; bps: number }[];
  untracedTooHigh: boolean;
}

const ownersOf = (app: Application, node: string) => app.holdings.filter((h) => h.of === node);
const portion = (app: Application, h: Holding) => (partyById(app, h.of)?.kind === "trust" ? 10_000 : h.bps);

/** What is left of an entity after its listed owners, in hundredths of a percent. */
export const remainder = (app: Application, node: string) => {
  const kind = partyById(app, node)?.kind;
  if (kind === "listed" || kind === "person") return 0;
  const listed = ownersOf(app, node);
  if (kind === "trust") return listed.length ? 0 : 10_000;
  return Math.max(0, 10_000 - listed.reduce((sum, h) => sum + h.bps, 0));
};

/** The names around the first ownership loop, or null. */
export function findLoop(app: Application): string[] | null {
  const done = new Set<string>();
  const path: string[] = [];
  const visit = (node: string): string[] | null => {
    if (path.includes(node)) return [...path.slice(path.indexOf(node)), node].map((n) => nameOf(app, n));
    if (done.has(node)) return null;
    path.push(node);
    for (const h of ownersOf(app, node)) {
      const loop = visit(h.owner);
      if (loop) return loop;
    }
    path.pop();
    done.add(node);
    return null;
  };
  for (const node of new Set([BUSINESS, ...app.holdings.map((h) => h.of)])) {
    const loop = visit(node);
    if (loop) return loop;
  }
  return null;
}

/** Entities from the business outwards, each after everything it holds. Needs a table without loops. */
function inOrder(app: Application): string[] {
  const seen = new Set<string>();
  const order: string[] = [];
  const visit = (node: string) => {
    if (seen.has(node)) return;
    seen.add(node);
    for (const h of ownersOf(app, node)) visit(h.owner);
    order.unshift(node);
  };
  visit(BUSINESS);
  return order;
}

const MAX_PATHS = 4;

function explain(app: Application, pid: string, shares: Map<string, Share>, total: Share): string {
  const parts: { text: string; share: Share }[] = [];
  const climb = (node: string, share: Share, via: string[]) => {
    if (parts.length > MAX_PATHS) return;
    for (const h of app.holdings.filter((x) => x.owner === node && shares.has(x.of))) {
      const next = times(share, portion(app, h));
      if (h.of === BUSINESS) {
        const chain = via.map((v) => nameOf(app, v)).reverse().join(", then ");
        parts.push({ share: next, text: via.length ? `${show(next)} through ${chain}` : `${show(next)} directly` });
      } else climb(h.of, next, [...via, h.of]);
    }
  };
  climb(pid, { n: 1n, k: 0 }, []);
  const direct = (t: string) => (t.endsWith("directly") ? 0 : 1);
  parts.sort((a, b) => direct(a.text) - direct(b.text));
  if (parts.length > MAX_PATHS) return `${show(total)} through more than ${MAX_PATHS} routes`;
  return parts.length === 1 ? parts[0].text : `${parts.map((p) => p.text).join(" + ")} = ${show(total)}`;
}

export function traceOwnership(app: Application, thresholdBps: number): Trace {
  const shares = new Map<string, Share>([[BUSINESS, { n: 1n, k: 0 }]]);
  const order = inOrder(app);
  for (const node of order)
    for (const h of ownersOf(app, node))
      shares.set(h.owner, plus(shares.get(h.owner) ?? ZERO, times(shares.get(node)!, portion(app, h))));

  const rows: TableRow[] = [];
  const listed = new Set<string>();
  const walk = (node: string, share: Share, depth: number) => {
    listed.add(node);
    for (const h of ownersOf(app, node)) {
      const own = times(share, portion(app, h));
      const hasOwners = ownersOf(app, h.owner).length > 0;
      const repeated = hasOwners && listed.has(h.owner);
      rows.push({ owner: h.owner, of: node, depth, bps: portion(app, h), effective: show(own), repeated });
      if (hasOwners && !repeated) walk(h.owner, own, depth + 1);
    }
  };
  walk(BUSINESS, { n: 1n, k: 0 }, 0);

  const people = order
    .filter((n) => partyById(app, n)?.kind === "person")
    .map((pid) => ({ pid, total: shares.get(pid)! }))
    .sort((a, b) => {
      const d = toBps(b.total) - toBps(a.total);
      return d || a.pid.localeCompare(b.pid, "en", { numeric: true });
    })
    .map(({ pid, total }) => ({
      id: pid,
      name: nameOf(app, pid),
      percent: show(total),
      qualifies: atLeast(total, thresholdBps),
      because: explain(app, pid, shares, total),
    }));

  let gap = ZERO;
  const untraced: Trace["untraced"] = [];
  for (const node of order) {
    const rest = remainder(app, node);
    if (rest === 0 || app.spread[node] === rest) continue;
    const share = times(shares.get(node)!, rest);
    gap = plus(gap, share);
    untraced.push({ node, percent: show(share), bps: toBps(share) });
  }
  return { people, rows, untraced, untracedTooHigh: untraced.length > 0 && atLeast(gap, thresholdBps) };
}
