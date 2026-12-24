import { build, isTest, judge, round, type Graph } from "./graph";
import type { Change, Fix, Policy, Repo, Verdict } from "./types";

export type Result = { net: number; freed: string[]; lost: string[]; free: number };
export type Plan = Result & { fixes: Fix[]; days: number };

const half = (n: number) => Math.max(0.5, Math.round(n * 2) / 2);

/** Refactors the graph itself suggests. Days are a starting guess from the number of imports to rewrite. */
export function candidates(repo: Repo): Fix[] {
  const g = build(repo, []);
  const out: Fix[] = [];
  const deep = new Map<string, number>(), users = new Map<string, { pkgs: Set<string>; files: Set<string> }>(), perName = new Map<string, Set<string>>();
  for (const [from, edges] of g.out) for (const e of edges) {
    const a = g.home.get(from), b = g.home.get(e.to);
    if (!a || !b || a === b) continue;
    if (!g.open.has(e.to)) deep.set(`${a} > ${b}`, (deep.get(`${a} > ${b}`) ?? 0) + 1);
    const p = g.packages.get(b)!;
    const u = users.get(b) ?? users.set(b, { pkgs: new Set(), files: new Set() }).get(b)!;
    u.pkgs.add(a); u.files.add(from);
    if (e.to !== p.entry) { perName.set(e.to, (perName.get(e.to) ?? new Set()).add(a)); continue; }
    const offered = g.files.get(p.entry)!.reexports;
    for (const f of new Set(e.names ? e.names.map((n) => offered[n]) : Object.values(offered))) if (f) perName.set(f, (perName.get(f) ?? new Set()).add(a));
  }
  for (const [pair, n] of deep) {
    const [consumer, provider] = pair.split(" > ");
    if (g.packages.get(provider)!.entry) out.push({ kind: "close", id: `close ${pair}`, consumer, provider, imports: n, days: half(0.5 + 0.2 * n) });
  }
  for (const [provider, u] of users) {
    if (!g.packages.get(provider)!.entry) continue;
    const parts = new Set(Object.values(g.files.get(g.packages.get(provider)!.entry!)!.reexports));
    if (parts.size > 1 && u.pkgs.size > 1) out.push({ kind: "split", id: `split ${provider}`, provider, imports: u.files.size, days: half(1 + 0.1 * u.files.size) });
  }
  for (const [file, pkgs] of perName) {
    const from = g.home.get(file)!, [to] = pkgs;
    const insiders = [...(g.into.get(file) ?? [])].filter((f) => g.home.get(f) === from && f !== g.packages.get(from)!.entry && !isTest(f));
    const needs = (g.out.get(file) ?? []).some((e) => g.home.get(e.to) === from);
    // Only a file in a package that several others share can be in the wrong place.
    if (pkgs.size === 1 && (users.get(from)?.pkgs.size ?? 0) > 1 && !insiders.length && !needs && file !== g.packages.get(from)!.entry) {
      const n = [...g.out].filter(([f, es]) => g.home.get(f) === to && es.some((e) => e.to === file || (e.to === g.packages.get(from)!.entry && e.names?.some((x) => g.files.get(e.to)!.reexports[x] === file)))).length;
      out.push({ kind: "move", id: `move ${file} > ${to}`, file, from, to, imports: n, days: half(0.5 + 0.1 * n) });
    }
  }
  for (const p of g.packages.values()) {
    const size = repo.files.filter((f) => g.home.get(f.path) === p.name).reduce((n, f) => n + f.lines, 0);
    if (!p.tested && size) out.push({ kind: "tests", id: `tests ${p.name}`, provider: p.name, imports: 0, days: half(1 + size / 1000) });
  }
  return out;
}

const lanes = (g: Graph, changes: Change[], policy: Policy) => changes.map((c) => judge(g, c, policy).reasons.length === 0);

export function freed(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy, before = lanes(build(repo, []), changes, policy)): Result {
  const after = lanes(build(repo, fixes), changes, policy);
  const gain = changes.filter((_, i) => after[i] && !before[i]).map((c) => c.id);
  const lost = changes.filter((_, i) => before[i] && !after[i]).map((c) => c.id);
  return { net: gain.length - lost.length, freed: gain, lost, free: after.filter(Boolean).length };
}

/** How many fixes are combined. Each one more doubles the work, so a larger repository gets fewer. */
export const depth = (repo: Repo) => (repo.files.length <= 200 ? 11 : repo.files.length <= 600 ? 8 : repo.files.length <= 1500 ? 7 : 6);

/** The refactors worth trying one by one. Up to 200 files that is all of them. Each try replays every change, so a larger
    repository gets those whose packages the most blocked changes touch. */
export function shortlist(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy): Fix[] {
  const most = repo.files.length <= 200 ? Infinity : Math.max(20, Math.round(60_000 / repo.files.length));
  if (fixes.length <= most) return fixes;
  const g = build(repo, []), blocked = changes.map((c) => judge(g, c, policy)).filter((v) => v.reasons.length);
  const touches = (f: Fix, v: Verdict) =>
    f.kind === "move" ? v.change.files.includes(f.file) : v.touched.includes(f.kind === "close" ? f.consumer : f.provider);
  return fixes.map((f) => [f, blocked.filter((v) => touches(f, v)).length] as const).sort((a, b) => b[1] - a[1] || b[0].imports - a[0].imports).slice(0, most).map(([f]) => f);
}

/** What each refactor adds on its own and within a selection. */
export function effects(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy, chosen: string[]): { alone: number; here: number }[] {
  const before = lanes(build(repo, []), changes, policy), net = (set: Fix[]) => freed(repo, changes, set, policy, before).net;
  const set = fixes.filter((f) => chosen.includes(f.id)), now = net(set);
  return fixes.map((f) => ({ alone: net([f]), here: set.includes(f) ? now - net(set.filter((x) => x !== f)) : net([...set, f]) - now }));
}

/** The fixes that ease at least one blocked change, most first. A fix counts if it helps on its own, or still helps when all
    others are done: some only matter once another one has opened the way. */
export function useful(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy): Fix[] {
  const today = build(repo, []);
  const blocked = changes.filter((c) => {
    const r = judge(today, c, policy).reasons;
    return r.length && !r.some((x) => x.kind === "protected" || x.kind === "outside");
  });
  const on = (set: Fix[]) => { const g = build(repo, set); return blocked.map((c) => judge(g, c, policy)); };
  const eased = (from: Verdict[], to: Verdict[]) => from.filter((v, i) => {
    const w = to[i], bare = (x: Verdict) => x.reasons.some((r) => r.kind === "tests");
    return w.owners.length < v.owners.length || w.lines < v.lines || w.minutes < v.minutes || (bare(v) && !bare(w));
  }).length;
  const none = on([]), all = on(fixes);
  return fixes.map((f) => [f, eased(none, on([f])), eased(on(fixes.filter((x) => x !== f)), all)] as const).filter(([, a, b]) => a + b > 0)
    .sort((x, y) => Math.max(y[1], y[2]) - Math.max(x[1], x[2]) || x[0].days - y[0].days).map(([f]) => f);
}

/** Every combination of the most useful fixes that fits the days. Fixes are not additive, so ranking them one by one would miss pairs. */
export function bestPlan(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy, budget: number): Plan {
  const pick = useful(repo, changes, fixes, policy).slice(0, depth(repo));
  const before = lanes(build(repo, []), changes, policy);
  let best: Plan = { ...freed(repo, changes, [], policy, before), fixes: [], days: 0 };
  for (let mask = 1; mask < 1 << pick.length; mask++) {
    const set = pick.filter((_, i) => mask & (1 << i));
    const days = round(set.reduce((n, f) => n + f.days, 0));
    if (days > budget) continue;
    const r = freed(repo, changes, set, policy, before);
    if (r.net > best.net || (r.net === best.net && r.net > 0 && (days < best.days || (days === best.days && set.length < best.fixes.length)))) best = { ...r, fixes: set, days };
  }
  return best;
}

/** What teams often do: start where the most imports break or cross the boundary. */
export function usualPlan(repo: Repo, changes: Change[], fixes: Fix[], policy: Policy, budget: number): Plan {
  const set: Fix[] = [];
  let days = 0;
  for (const f of [...fixes].sort((a, b) => b.imports - a.imports || a.days - b.days)) if (f.imports && days + f.days <= budget) { set.push(f); days += f.days; }
  return { ...freed(repo, changes, set, policy), fixes: set, days: round(days) };
}
