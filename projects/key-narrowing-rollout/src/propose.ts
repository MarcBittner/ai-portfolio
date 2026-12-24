import { covers, type Grant } from "./grants.ts";

/**
 * One pair that exists and was never used costs 1. A line costs a thousandth of that, and holds four names.
 * It must stay that small: a set that is easier to read is no reason to let a key delete production.
 */
export const linePrice = 0.001;
export const LIST_LINE = 4;
/** Up to this many groups every combination is tried. */
export const EXACT_LIMIT = 12;
const RECENT = 30 * 86_400_000;

export interface Used { resource: string; firstSeen: number; group: string | null }
export interface Offer { grant: Grant; covers: number; adds: string[]; notIn: string[] }
export interface Proposed { grants: Grant[]; search: "exact" | "greedy"; tried: number; offers: Offer[] }

const linesFor = (names: number) => Math.ceil(names / LIST_LINE);

export function priceOf(grants: Grant[], used: string[], existing: string[]): number {
  const usedSet = new Set(used);
  const waste = existing.filter((r) => !usedSet.has(r) && grants.some((g) => covers(g, g.action, r))).length;
  return waste + linePrice * grants.reduce((n, g) => n + (g.kind === "one" || g.kind === "list" ? linesFor(g.resources.length) : 1), 0);
}

/** `namesOnly`: what exists is not known, so the unused power of anything wider cannot be counted and it is not proposed. */
export function proposeAction(action: string, used: Used[], existing: string[], { end, namesOnly }: { end: number; namesOnly?: boolean }): Proposed {
  const usedSet = new Set(used.map((u) => u.resource));
  const unused = existing.filter((r) => !usedSet.has(r));
  const groups = new Map<string, { size: number; waste: number }>();
  for (const u of used) if (u.group && !namesOnly) groups.set(u.group, { size: (groups.get(u.group)?.size ?? 0) + 1, waste: 0 });
  for (const [prefix, g] of groups) g.waste = unused.filter((r) => r.startsWith(prefix)).length;
  const list = [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));

  // Groups do not overlap, so a choice is its groups plus the names that are left.
  const price = (pick: number[]) => {
    let left = usedSet.size, waste = 0;
    for (const i of pick) { waste += list[i]![1].waste; left -= list[i]![1].size; }
    return waste + linePrice * (pick.length + linesFor(left));
  };
  let best: number[] = [], bestPrice = price([]), tried = 1;
  const search = list.length <= EXACT_LIMIT ? "exact" : "greedy";
  if (search === "exact") {
    for (let mask = 1; mask < 2 ** list.length; mask++, tried++) {
      const pick = list.flatMap((_, i) => (mask & (1 << i) ? [i] : []));
      const p = price(pick);
      // At the same price the set with fewer wide lines wins.
      if (p < bestPrice || (p === bestPrice && pick.length < best.length)) { best = pick; bestPrice = p; }
    }
  } else {
    // One pass: a group is taken when it saves more lines than the unused power it brings.
    best = list.flatMap(([, g], i) => ((linePrice * g.size) / LIST_LINE > g.waste + linePrice ? [i] : []));
    bestPrice = price(best); tried += list.length;
  }

  const org = usedSet.size === 1 && usedSet.has("org");
  if (!org && !namesOnly && unused.length + linePrice < bestPrice) {
    return { grants: [{ action, kind: "all", resources: ["*"] }], search, tried: tried + 1, offers: [] };
  }
  const wide = best.map((i): Grant => ({ action, kind: "environment", resources: [list[i]![0]] }));
  const rest = used.filter((u) => !wide.some((g) => covers(g, action, u.resource)));
  const resources = rest.map((u) => u.resource).sort();
  const grants = [...wide];
  if (resources.length) grants.push({ action, kind: resources.length > 1 ? "list" : "one", resources });
  return { grants, search, tried: tried + 1, offers: offersFor(action, rest, existing, usedSet, end) };
}

/** Names that share a beginning. The price above cannot judge them: their power is in names that do not exist yet. So a person decides. */
function offersFor(action: string, rest: Used[], existing: string[], usedSet: Set<string>, end: number): Offer[] {
  const by = new Map<string, Used[]>();
  for (const u of rest) {
    const from = u.resource.lastIndexOf("/") + 1;
    for (let i = from + 1; i < u.resource.length; i++) {
      if ("-_.".includes(u.resource[i - 1]!)) {
        const p = u.resource.slice(0, i);
        by.set(p, [...(by.get(p) ?? []), u]);
      }
    }
  }
  const good = [...by].filter(([, u]) => u.length >= 3 && u.some((x) => x.firstSeen > end - RECENT))
    .sort(([a, u], [b, v]) => v.length - u.length || b.length - a.length);
  const taken = new Set<string>(), out: Offer[] = [];
  for (const [prefix, u] of good) {
    if (u.some((x) => taken.has(x.resource))) continue;
    u.forEach((x) => taken.add(x.resource));
    const graph = prefix.slice(0, prefix.indexOf("/") + 1);
    out.push({
      grant: { action, kind: "prefix", resources: [prefix] }, covers: u.length,
      adds: existing.filter((r) => r.startsWith(prefix) && !usedSet.has(r)),
      notIn: existing.filter((r) => r.startsWith(graph) && !r.startsWith(prefix)),
    });
  }
  return out;
}
