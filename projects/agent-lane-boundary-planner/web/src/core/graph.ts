import type { Change, Fix, Package, Policy, Reason, Repo, SourceFile, Verdict } from "./types";

type Edge = { to: string; names: string[] | null };
export type Graph = {
  files: Map<string, SourceFile>; packages: Map<string, Package>; home: Map<string, string>; owner: (path: string, pkg: string) => string;
  /** What each file offers on behalf of others, by name. */
  offers: Map<string, Record<string, string>>;
  out: Map<string, Edge[]>; into: Map<string, Set<string>>; open: Set<string>; dirs: [string, string][];
};

const inside = (dirs: [string, string][], path: string) => dirs.find(([dir]) => path.startsWith(`${dir}/`))?.[1];

/** The repository as it would be after the fixes. Order matters: close, then move, then split, so a split also covers names a close added. */
export function build(repo: Repo, fixes: Fix[]): Graph {
  const files = new Map(repo.files.map((f) => [f.path, f]));
  const packages = new Map(repo.packages.map((p) => [p.name, { ...p }]));
  const dirs = repo.packages.map((p): [string, string] => [p.dir, p.name]).sort((a, b) => b[0].length - a[0].length);
  const home = new Map<string, string>();
  for (const f of repo.files) { const p = inside(dirs, f.path); if (p) home.set(f.path, p); }
  const out = new Map(repo.files.map((f) => [f.path, f.imports.map((i): Edge => ({ to: i.to, names: i.names }))]));
  const names = new Map(repo.files.map((f) => [f.path, { ...f.reexports }]));
  const open = new Set(repo.packages.flatMap((p) => [...(p.entry ? [p.entry] : []), ...p.publicFiles]));
  const moved = new Map<string, string>();

  for (const fix of fixes) {
    if (fix.kind !== "close") continue;
    const entry = packages.get(fix.provider)?.entry;
    if (!entry) continue;
    for (const [from, edges] of out) {
      if (home.get(from) !== fix.consumer) continue;
      for (const e of edges) {
        if (home.get(e.to) !== fix.provider || open.has(e.to)) continue;
        const offered = names.get(entry)!;
        for (const n of e.names ?? []) offered[n] ??= e.to;
        const entryEdges = out.get(entry)!;
        if (!entryEdges.some((x) => x.to === e.to)) entryEdges.push({ to: e.to, names: e.names });
        e.to = entry;
      }
    }
  }
  /** Sends the names that lead to a wanted file straight there and leaves the rest on the entry. */
  const direct = (entry: string, wanted: (file: string) => boolean, skip: string) => {
    for (const [from, edges] of out) {
      if (home.get(from) === skip) continue;
      out.set(from, edges.flatMap((e) => {
        if (e.to !== entry || !e.names) return [e];
        const by = new Map<string, string[]>();
        for (const n of e.names) {
          const file = names.get(entry)![n];
          const to = file && wanted(file) ? file : entry;
          by.set(to, [...(by.get(to) ?? []), n]);
        }
        return [...by].map(([to, ns]) => ({ to, names: ns }));
      }));
    }
  };
  for (const fix of fixes) {
    if (fix.kind !== "move") continue;
    const entry = packages.get(fix.from)?.entry;
    home.set(fix.file, fix.to);
    moved.set(fix.file, packages.get(fix.to)!.owner);
    if (!entry) continue;
    direct(entry, (f) => f === fix.file, "");
    out.set(entry, out.get(entry)!.filter((e) => e.to !== fix.file));
  }
  for (const fix of fixes) {
    if (fix.kind === "tests") {
      const p = packages.get(fix.provider)!;
      p.tested = true;
    }
    if (fix.kind !== "split") continue;
    const entry = packages.get(fix.provider)?.entry;
    if (!entry) continue;
    direct(entry, (f) => home.get(f) === fix.provider, fix.provider);
    for (const f of Object.values(names.get(entry)!)) if (home.get(f) === fix.provider) open.add(f);
  }
  const into = new Map<string, Set<string>>();
  for (const [from, edges] of out) for (const e of edges) (into.get(e.to) ?? into.set(e.to, new Set()).get(e.to)!).add(from);
  return { files, packages, home, out, into, open, dirs, offers: names, owner: (path, pkg) => moved.get(path) ?? repo.owners[path] ?? packages.get(pkg)!.owner };
}

export function walk(start: string[], next: (f: string) => Iterable<string>): Set<string> {
  const seen = new Set(start), queue = [...start];
  for (let f = queue.pop(); f !== undefined; f = queue.pop()) for (const n of next(f)) if (!seen.has(n)) { seen.add(n); queue.push(n); }
  return seen;
}

export const isTest = (path: string) => /\.(test|spec)\.|(^|\/)(__tests__|tests?)\//.test(path);

const patterns = new Map<string, RegExp>();
export function matches(pattern: string, path: string): boolean {
  let r = patterns.get(pattern);
  if (!r) {
    const body = pattern.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*\*\/|\*\*|\*|\?/g, (m) => (m === "**/" ? "(?:.*/)?" : m === "**" ? ".*" : m === "*" ? "[^/]*" : "[^/]"));
    patterns.set(pattern, (r = new RegExp(`^${body}$`)));
  }
  return r.test(path);
}

export function judge(g: Graph, change: Change, policy: Policy): Verdict {
  const homes = change.files.map((f) => [f, g.home.get(f) ?? inside(g.dirs, f)] as const);
  const touched = [...new Set(homes.flatMap(([, p]) => (p ? [p] : [])))].sort();
  const outside = homes.filter(([, p]) => !p).map(([f]) => f);
  // A new, deleted or non-code file could matter to anyone who uses the package, so it counts as its entry.
  // A test file that is not in the snapshot is used by nobody. Its owner and its path still count below.
  const roots = [...new Set(homes.flatMap(([f, p]) => (g.files.has(f) ? [f] : p && !isTest(f) && g.packages.get(p)!.entry ? [g.packages.get(p)!.entry!] : [])))];

  const context = new Set(roots);
  for (const f of roots) for (const e of g.out.get(f) ?? []) {
    context.add(e.to);
    const there = g.home.get(e.to);
    if (there !== g.home.get(f) && !g.open.has(e.to)) {
      for (const x of walk([e.to], (y) => (g.out.get(y) ?? []).map((z) => z.to).filter((z) => g.home.get(z) === there))) context.add(x);
    }
  }
  const reached = walk(roots, (f) => g.into.get(f) ?? []);
  const affected = [...new Set([...touched, ...[...reached].flatMap((f) => g.home.get(f) ?? [])])].sort();
  const lines = [...context].reduce((n, f) => n + (g.files.get(f)?.lines ?? 0), 0);
  const minutes = affected.reduce((n, p) => n + g.packages.get(p)!.minutes, 0);
  const owners = [...new Set(homes.flatMap(([f, p]) => (p ? [g.owner(f, p)] : [])))].sort();

  const reasons: Reason[] = [];
  const hit = change.files.filter((f) => policy.protectedPaths.some((p) => matches(p, f)));
  if (hit.length) reasons.push({ kind: "protected", text: `Touches a protected path: ${hit[0]}` });
  if (outside.length || !change.files.length) reasons.push({ kind: "outside", text: outside.length ? `${outside[0]} is in no package` : "No files" });
  if (owners.length > 1) reasons.push({ kind: "owners", text: `Crosses ${owners.length} owners: ${owners.join(", ")}` });
  if (lines > policy.contextLines) reasons.push({ kind: "context", text: `Needs ${lines.toLocaleString("en-US")} lines of reading, limit ${policy.contextLines.toLocaleString("en-US")}` });
  if (minutes > policy.verifyMinutes) reasons.push({ kind: "verify", text: `Reaches ${affected.length} packages: ${round(minutes)} test minutes, limit ${policy.verifyMinutes}` });
  const bare = touched.filter((p) => !g.packages.get(p)!.tested);
  if (bare.length) reasons.push({ kind: "tests", text: `No tests in ${bare.join(", ")}` });
  return { change, reasons, lines, minutes: round(minutes), owners, context: [...context], affected, touched };
}

export const round = (n: number) => Math.round(n * 10) / 10;
