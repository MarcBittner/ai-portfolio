import { build, judge, walk } from "./graph";
import type { Fix, Policy, Repo } from "./types";

export type Rewrite = { file: string; names: string[] | null; from: string; to: string };

export function fileMoves(repo: Repo, fixes: Fix[]): { from: string; to: string }[] {
  const g = build(repo, []);
  return fixes.flatMap((f) => {
    if (f.kind !== "move") return [];
    const to = g.packages.get(f.to)!, folder = to.entry ? to.entry.replace(/[^/]+$/, "") : `${to.dir}/`;
    return [{ from: f.file, to: folder + f.file.split("/").at(-1) }];
  });
}

/** What the entries must offer or stop offering, so that the rewritten imports resolve. */
export function entryEdits(repo: Repo, fixes: Fix[]): string[] {
  const a = build(repo, []), b = build(repo, fixes);
  return [...b.packages.values()].flatMap(({ name, entry }) => {
    if (!entry) return [];
    const before = a.offers.get(entry)!, byFile = new Map<string, string[]>();
    for (const [n, file] of Object.entries(b.offers.get(entry)!)) if (!(n in before) || b.home.get(file) !== a.home.get(file)) byFile.set(file, [...(byFile.get(file) ?? []), n]);
    return [...byFile].map(([file, ns]) => b.home.get(file) === name
      ? `${entry}: also export { ${ns.join(", ")} } from ${file}`
      : `${entry}: stop exporting { ${ns.join(", ")} }, it moves to ${b.home.get(file)}`);
  });
}

/** Every import statement that differs between today's graph and the one after the fixes. */
export function rewrites(repo: Repo, fixes: Fix[]): Rewrite[] {
  const a = build(repo, []), b = build(repo, fixes), out: Rewrite[] = [];
  const placed = new Map(fileMoves(repo, fixes).map((m) => [m.from, m.to])), now = (f: string) => placed.get(f) ?? f;
  for (const [file, before] of a.out) {
    const after = b.out.get(file)!;
    for (const e of after) {
      if (before.some((x) => x.to === e.to && String(x.names) === String(e.names))) continue;
      const old = before.find((x) => x.to !== e.to && (x.names && e.names ? e.names.some((n) => x.names!.includes(n)) : x.names === e.names));
      // An edge without an old import is the entry offering a name, which the exports list covers.
      if (old && now(e.to) !== old.to && a.home.get(file) !== a.home.get(old.to)) out.push({ file: now(file), names: e.names, from: old.to, to: now(e.to) });
    }
  }
  return out;
}

export function exportsBlock(repo: Repo, fixes: Fix[]): { path: string; text: string } | null {
  const split = fixes.filter((f) => f.kind === "split");
  if (!split.length) return null;
  const g = build(repo, fixes);
  const blocks = split.map((f) => {
    const p = g.packages.get(f.provider)!, rel = (x: string) => `.${x.slice(p.dir.length)}`;
    const parts = [...g.open].filter((x) => g.home.get(x) === p.name && x !== p.entry).sort();
    return { path: `${p.dir}/package.json`, text: JSON.stringify({ exports: { ".": rel(p.entry!), ...Object.fromEntries(parts.map((x) => [rel(x).replace(/^\.\/src/, ".").replace(/\.[cm]?[jt]sx?$/, ""), rel(x)])) } }, null, 2) };
  });
  return { path: blocks.map((b) => b.path).join(", "), text: blocks.map((b) => b.text).join("\n") };
}

export function agentsFile(repo: Repo, fixes: Fix[], name: string, policy: Policy): string {
  const g = build(repo, fixes), p = g.packages.get(name)!;
  const own = [...g.files.keys()].filter((f) => g.home.get(f) === name);
  const direct = new Set(own.flatMap((f) => (g.out.get(f) ?? []).map((e) => e.to)).filter((f) => g.home.get(f) !== name));
  const size = (f: string) => `${f} (${g.files.get(f)?.lines ?? 0} lines)`;
  const contracts = [...direct].filter((f) => g.open.has(f)).sort();
  const deep = [...walk([...direct].filter((f) => !g.open.has(f)), (f) => (g.out.get(f) ?? []).map((e) => e.to).filter((x) => g.home.get(x) === g.home.get(f)))].sort();
  const v = own.length ? judge(g, { id: "", title: "", files: own }, policy) : null;
  const list = (xs: string[]) => (xs.length ? xs.map((x) => `- ${x}`).join("\n") : "- nothing");
  const foreign = fileMoves(repo, fixes).filter((m) => own.includes(m.from));
  return `# ${name}

Owner: ${p.owner}

## You may change
- ${p.dir}/${foreign.length ? `\n${foreign.map((m) => `- ${m.to} (now ${m.from})`).join("\n")}` : ""}

## Read first
${list(contracts.map(size))}
${deep.length ? `\nThis package reaches past an entry, so read these too:\n${list(deep.map(size))}\n` : ""}
## Run before you finish
- Tests of the packages your change reaches. At most: ${(v?.affected ?? [name]).join(", ")} (${v?.minutes ?? p.minutes} test minutes)
${p.tested ? "" : "- This package has no tests. Add one for what you change, and ask a person to review.\n"}
## Stop and ask a person when
- the change needs a file outside this list
- it touches ${policy.protectedPaths.join(" or ") || "a protected path"}
- it needs more than ${policy.contextLines.toLocaleString("en-US")} lines of reading or ${policy.verifyMinutes} test minutes
- a test has to be removed, skipped or loosened to pass
`;
}

export function pathsIn(text: string): string[] {
  const diff = [...text.matchAll(/^diff --git "?a\/(.+?)"? "?b\/([^"\n]+)"?$/gm)].flatMap((m) => [m[1], m[2]]);
  const plus = diff.length ? diff : [...text.matchAll(/^(?:---|\+\+\+) (?:[ab]\/)?(\S+)/gm)].map((m) => m[1]).filter((p) => p !== "/dev/null");
  return [...new Set(plus.length ? plus : text.split("\n").map((l) => l.trim()).filter(Boolean))];
}
