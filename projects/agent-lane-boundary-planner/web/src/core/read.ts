import { matches } from "./graph";
import type { Change, Import, Package, Repo, SourceFile } from "./types";

const CODE = /\.(ts|tsx|js|jsx|mjs|cjs|mts|cts)$/;
const SKIP = /(^|\/)(node_modules|dist|build|out|coverage|\.git|\.next|\.nx|\.turbo)\//;
export const wanted = (path: string) =>
  !SKIP.test(path) && (/(^|\/)(package\.json|project\.json|tsconfig(\.base)?\.json|CODEOWNERS)$/.test(path) || (CODE.test(path) && !path.endsWith(".d.ts")));
const TEST = /\.(test|spec)\.[cm]?[jt]sx?$|(^|\/)__tests__\//;

/** Blanks out comments, and strings that are not module names, so text that looks like an import is not read as one. */
function clean(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`/g, (m, at: number) => {
    if (m[0] === "/") return m.replace(/[^\n]/g, " ");
    if (m[0] === "`") return "``";
    return /(from|import|require\(|import\()\s*$/.test(text.slice(Math.max(0, at - 12), at)) ? m : '""';
  });
}
/** JSON with comments and trailing commas, as tsconfig files have. */
function json(text: string): any {
  try {
    return JSON.parse(text.replace(/"(?:\\.|[^"\\])*"|\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, (m) => (m[0] === '"' ? m : "")).replace(/,(\s*[}\]])/g, "$1"));
  } catch { return {}; }
}
const normal = (path: string) => {
  const out: string[] = [];
  for (const p of path.split("/")) { if (p === "..") out.pop(); else if (p && p !== ".") out.push(p); }
  return out.join("/");
};

export function readRepo(tree: Record<string, string>): Repo {
  const paths = Object.keys(tree).filter(wanted).sort();
  const has = new Set(paths);
  const file = (base: string): string | null => {
    const b = normal(base), stem = b.replace(/\.[cm]?jsx?$/, "");
    for (const x of [b, ...["ts", "tsx", "mts", "cts", "js", "jsx", "mjs", "cjs"].flatMap((e) => [`${stem}.${e}`, `${b}.${e}`]), ...["ts", "tsx", "js", "jsx"].map((e) => `${b}/index.${e}`)]) if (has.has(x) && CODE.test(x)) return x;
    return null;
  };
  const source = (dir: string, target: string) => file(`${dir}/${target}`) ?? file(`${dir}/${target.replace(/^(\.\/)?(dist|build|lib|out)\//, "src/")}`);

  const alias: [string, string[]][] = [];
  for (const p of ["tsconfig.base.json", "tsconfig.json"]) if (tree[p]) {
    const o = json(tree[p]).compilerOptions ?? {};
    for (const [k, v] of Object.entries(o.paths ?? {})) if (Array.isArray(v)) alias.push([k, v.map((x) => normal(`${o.baseUrl ?? "."}/${x}`))]);
  }
  const dirs = [...new Set(paths.filter((p) => /\/(package|project)\.json$/.test(p)).map((p) => p.replace(/\/[^/]+$/, "")))].sort();
  if (!dirs.length) throw new Error("No package.json or project.json was found below the top folder. Open the root of a monorepo.");
  const byDir = [...dirs].sort((a, b) => b.length - a.length);
  const home = (path: string) => byDir.find((d) => path.startsWith(`${d}/`));

  const rules = ["CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS"].map((p) => tree[p]).find(Boolean)?.split("\n")
    .map((l) => l.replace(/#.*/, "").trim().split(/\s+/)).filter((l) => l.length > 1) ?? [];
  const owner = (path: string) => {
    let found = "";
    for (const [raw, ...who] of rules) {
      const anchored = raw.replace(/\/$/, "").includes("/"), body = raw.replace(/^\//, "").replace(/\/$/, "");
      const p = anchored ? body : `**/${body}`;
      if (matches(p, path) || matches(`${p}/**`, path)) found = who.join(" ");
    }
    return found;
  };

  const exportsOf = new Map<string, Record<string, string>>();
  const packages: (Package & { id: string })[] = dirs.map((dir) => {
    const j = json(tree[`${dir}/package.json`] ?? "{}"), n = json(tree[`${dir}/project.json`] ?? "{}");
    const first = (v: any): string | null => (typeof v === "string" ? v : v && typeof v === "object" ? first(v.source ?? v.types ?? v.import ?? v.default ?? Object.values(v)[0]) : null);
    const map: Record<string, string> = {};
    if (j.exports && typeof j.exports === "object" && Object.keys(j.exports).some((k) => k.startsWith("."))) {
      for (const [k, v] of Object.entries(j.exports)) { const t = first(v), f = t && source(dir, t); if (f) map[k] = f; }
    }
    const main = map["."] ?? [first(j.exports && !Object.keys(map).length ? j.exports : null), j.source, j.module, j.main, j.types]
      .filter((x) => typeof x === "string").map((x) => source(dir, x)).find(Boolean)
      ?? alias.filter(([k]) => !k.includes("*")).flatMap(([, v]) => v).map(file).find((f) => f && home(f) === dir)
      ?? file(`${dir}/src/index`) ?? file(`${dir}/index`) ?? null;
    exportsOf.set(dir, map);
    const tests = paths.filter((p) => home(p) === dir && TEST.test(p)).length;
    const name = j.name ?? n.name ?? dir;
    // Test time is not in a repository, so it is guessed: one minute, and half a minute for each test file.
    return { id: name, name, dir, entry: main, publicFiles: Object.entries(map).filter(([k]) => k !== ".").map(([, f]) => f), owner: owner(`${dir}/x`) || dir, tested: tests > 0, minutes: 1 + tests / 2 };
  });
  const byName = new Map(packages.map((p) => [p.id, p]));

  const resolve = (from: string, spec: string): string | null => {
    if (spec.startsWith(".")) return file(`${from.replace(/\/?[^/]+$/, "")}/${spec}`);
    const pkg = byName.get(spec);
    if (pkg?.entry) return pkg.entry;
    for (const [k, targets] of alias) {
      const [head, tail] = k.split("*");
      if (tail === undefined ? spec !== k : !(spec.startsWith(head) && spec.endsWith(tail))) continue;
      const mid = tail === undefined ? "" : spec.slice(head.length, spec.length - tail.length || undefined);
      for (const t of targets) { const f = file(t.replace("*", mid)); if (f) return f; }
    }
    const parent = [...byName.keys()].filter((n) => spec.startsWith(`${n}/`)).sort((a, b) => b.length - a.length)[0];
    if (!parent) return null;
    const p = byName.get(parent)!, sub = spec.slice(parent.length + 1);
    return exportsOf.get(p.dir)![`./${sub}`] ?? file(`${p.dir}/${sub}`) ?? file(`${p.dir}/src/${sub}`);
  };

  const list = (braces: string) => braces.split(",").map((x) => x.trim().replace(/^type\s+/, "")).filter(Boolean).map((x) => x.split(/\s+as\s+/) as [string, string?]);
  const raw = new Map<string, { file: SourceFile; stars: string[]; named: [string, string, string][] }>();
  for (const path of paths.filter((p) => CODE.test(p))) {
    const text = clean(tree[path]);
    const imports: Import[] = [], stars: string[] = [], named: [string, string, string][] = [];
    const found: [number, string, string[] | null, "in" | "star" | "out", [string, string?][]][] = [];
    for (const m of text.matchAll(/\bimport\s+(?:type\s+)?([\w$*\s{},]+?)\s*from\s*["']([^"']+)["']/g)) {
      const braces = /\{([^}]*)\}/.exec(m[1]), plain = m[1].replace(/\{[^}]*\}/, "").replace(/,/g, " ").trim();
      found.push([m.index, m[2], plain.includes("*") ? null : [...(plain ? ["default"] : []), ...(braces ? list(braces[1]).map((x) => x[0]) : [])], "in", []]);
    }
    for (const m of text.matchAll(/\bimport\s*["']([^"']+)["']|\b(?:import|require)\(\s*["']([^"']+)["']/g)) found.push([m.index, m[1] ?? m[2], null, "in", []]);
    for (const m of text.matchAll(/\bexport\s+(?:type\s+)?(?:(\*)(?:\s+as\s+[\w$]+)?|\{([^}]*)\})\s*from\s*["']([^"']+)["']/g)) {
      found.push([m.index, m[3], m[1] ? null : list(m[2]).map((x) => x[0]), m[1] ? "star" : "out", m[1] ? [] : list(m[2])]);
    }
    for (const [, spec, names, kind, pairs] of found.sort((a, b) => a[0] - b[0])) {
      const to = resolve(path, spec);
      if (!to || to === path) continue;
      imports.push({ to, names });
      if (kind === "star") stars.push(to);
      for (const [name, as] of pairs) named.push([as ?? name, name, to]);
    }
    const exports = [...text.matchAll(/\bexport\s+(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?(?:const|let|var|function\*?|class|type|interface|enum|namespace)\s+([\w$]+)/g)].map((m) => m[1]);
    for (const m of text.matchAll(/\bexport\s+(?:type\s+)?\{([^}]*)\}(?!\s*from)/g)) exports.push(...list(m[1]).map(([a, b]) => b ?? a));
    if (/\bexport\s+default\b/.test(text)) exports.push("default");
    raw.set(path, { file: { path, lines: tree[path].split("\n").length, imports, exports: [...new Set(exports)], reexports: {} }, stars, named });
  }
  const define = (path: string, name: string, seen = new Set<string>()): string | null => {
    const r = raw.get(path);
    if (!r || seen.has(path)) return null;
    seen.add(path);
    if (r.file.exports.includes(name)) return path;
    const n = r.named.find((x) => x[0] === name);
    if (n) return define(n[2], n[1], seen) ?? n[2];
    for (const s of r.stars) { const f = define(s, name, seen); if (f) return f; }
    return null;
  };
  const offered = (path: string, seen = new Set<string>()): string[] => {
    const r = raw.get(path);
    if (!r || seen.has(path)) return [];
    seen.add(path);
    return [...r.file.exports, ...r.named.map((x) => x[0]), ...r.stars.flatMap((s) => offered(s, seen).filter((n) => n !== "default"))];
  };
  for (const [path, r] of raw) for (const n of new Set(offered(path))) { const f = define(path, n); if (f && f !== path) r.file.reexports[n] = f; }

  const files = [...raw.values()].map((r) => r.file).filter((f) => home(f.path));
  return { packages: packages.map(({ id: _, ...p }) => p), files, owners: Object.fromEntries(files.flatMap((f) => { const o = owner(f.path); return o ? [[f.path, o]] : []; })) };
}

export function parseLog(text: string): Change[] {
  if (!text.trim()) throw new Error("The git log is empty.");
  const out: Change[] = [];
  let current: Change | null = null;
  for (const line of text.split(/\r?\n/).map((l) => l.trim())) {
    const m = /^commit (\S+)\s*(.*)$/.exec(line);
    if (m) { if (out.length === 500) break; out.push((current = { id: m[1], title: m[2] || "(no title)", files: [] })); }
    else if (line && current) current.files.push(line);
    else if (line) throw new Error('The first line must start with "commit". Use the command shown above.');
  }
  return out.filter((c) => c.files.length);
}
