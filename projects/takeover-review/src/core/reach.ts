import ts from "typescript";
import type { Statement } from "./load.ts";
import type { Model } from "./tenancy.ts";
import type { Files, Unreached } from "./types.ts";

export type Sources = Map<string, ts.SourceFile>;

const CODE = /\.(tsx?|jsx?|mjs|cjs)$/;
const FRAMEWORK = /(^|\/)(app|pages)\/(.*\/)?(page|layout|route|loading|error|global-error|not-found|template|default|sitemap|robots|manifest|icon|opengraph-image)\.(tsx?|jsx?)$/;
const ENTRY = [
  FRAMEWORK, /(^|\/)pages\/.*\.(tsx?|jsx?)$/, /(^|\/)(middleware|proxy|instrumentation)\.(ts|js)$/, /\.config\.(ts|js|mjs|cjs)$/, /\.d\.ts$/,
  /\.(test|spec|stories)\.\w+$/, /(^|\/)(__tests__|tests?|e2e|scripts|supabase\/functions)\//, /^(src\/)?(index|main|server|app|cli)\.(tsx?|jsx?|mjs)$/,
];

export function parse(files: Files): Sources {
  return new Map(Object.keys(files).filter((name) => CODE.test(name))
    .map((name) => [name, ts.createSourceFile(name, files[name]!, ts.ScriptTarget.Latest, true, /x$/.test(name) ? ts.ScriptKind.TSX : ts.ScriptKind.TS)]));
}

export const lineOf = (node: ts.Node): number => {
  const source = node.getSourceFile();
  return source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1;
};
export function visit(node: ts.Node, see: (node: ts.Node) => void): void {
  see(node);
  node.forEachChild((child) => visit(child, see));
}
const lineCount = (text: string): number => text.replace(/\n$/, "").split("\n").length;

/** Every import in a file: where it points and which names it takes. "*" stands for all of them. */
function imports(source: ts.SourceFile): { from: string; names: string[] }[] {
  const found: { from: string; names: string[] }[] = [];
  visit(source, (node) => {
    if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
      const names: string[] = [];
      if (ts.isImportDeclaration(node)) {
        const clause = node.importClause;
        if (clause?.name) names.push("default");
        if (clause?.namedBindings) names.push(...(ts.isNamespaceImport(clause.namedBindings) ? ["*"] : clause.namedBindings.elements.map((e) => (e.propertyName ?? e.name).text)));
      } else names.push(...(node.exportClause && ts.isNamedExports(node.exportClause) ? node.exportClause.elements.map((e) => (e.propertyName ?? e.name).text) : ["*"]));
      found.push({ from: node.moduleSpecifier.text, names });
    }
    const [target] = ts.isCallExpression(node) || ts.isNewExpression(node) ? node.arguments ?? [] : [];
    if (target && ts.isStringLiteral(target)) {
      const callee = (node as ts.CallExpression).expression;
      if (callee.kind === ts.SyntaxKind.ImportKeyword || /^(require|URL)$/.test(callee.getText())) found.push({ from: target.text, names: ["*"] });
    }
  });
  return found;
}

function exported(source: ts.SourceFile): { name: string; line: number }[] {
  return source.statements.flatMap((node) => {
    if (!ts.canHaveModifiers(node) || !ts.getModifiers(node)?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword)) return [];
    if (ts.getModifiers(node)!.some((m) => m.kind === ts.SyntaxKind.DefaultKeyword)) return [{ name: "default", line: lineOf(node) }];
    if (ts.isVariableStatement(node)) return node.declarationList.declarations.map((d) => ({ name: d.name.getText(), line: lineOf(d) }));
    const name = (node as ts.FunctionDeclaration).name;
    return name && !ts.isInterfaceDeclaration(node) && !ts.isTypeAliasDeclaration(node) ? [{ name: name.text, line: lineOf(node) }] : [];
  });
}

export function findUnreached(files: Files, sources: Sources): Omit<Unreached, "tables"> & { reached: Set<string> } {
  const read = (name: string) => ts.parseConfigFileTextToJson(name, files[name] ?? "{}").config ?? {};
  const pkg = read("package.json");
  const aliases = Object.keys(files).filter((name) => /(^|\/)tsconfig\.json$/.test(name)).flatMap((name) => {
    const options = read(name).compilerOptions ?? {};
    const base = [name.replace(/[^/]*$/, ""), (options.baseUrl ?? ".")].join("");
    return Object.entries((options.paths ?? {}) as Record<string, string[]>).map(([from, [to]]) => [from.replace(/\*$/, ""), join(base, (to ?? "").replace(/\*$/, ""))] as const);
  });
  const resolve = (from: string, target: string): string | null => {
    const alias = aliases.find(([prefix]) => prefix && target.startsWith(prefix));
    const path = target.startsWith(".") ? join(from.replace(/[^/]*$/, ""), target) : alias ? join(alias[1], target.slice(alias[0].length)) : null;
    if (path === null) return null;
    const bare = path.replace(/\.(m|c)?jsx?$/, "");
    return [path, ...["ts", "tsx", "js", "jsx", "mjs"].flatMap((ext) => [`${path}.${ext}`, `${bare}.${ext}`, `${path}/index.${ext}`])].find((name) => name in files) ?? null;
  };

  const links = new Map([...sources].map(([name, source]) => [name, imports(source).map((link) => ({ ...link, file: resolve(name, link.from) }))]));
  const mentioned = JSON.stringify([pkg.main, pkg.module, pkg.bin, pkg.exports, pkg.scripts]) + Object.keys(files).filter((n) => n.endsWith(".html")).map((n) => files[n]).join("");
  const isEntry = (name: string): boolean => ENTRY.some((pattern) => pattern.test(name)) || mentioned.includes(name.replace(/^src\//, ""));
  const queue = [...sources.keys()].filter(isEntry);
  const reached = new Set(queue);
  for (const name of queue) for (const { file } of links.get(name) ?? []) if (file && sources.has(file) && !reached.has(file)) { reached.add(file); queue.push(file); }

  const dead = [...sources.keys()].filter((name) => !reached.has(name)).map((file) => {
    const by = [...links].filter(([, list]) => list.some((link) => link.file === file)).map(([name]) => name);
    return { file, lines: lineCount(files[file]!), reason: by.length ? `Imported only by ${by.length === 1 ? by[0] : `${by.length} files`} that nothing reaches.` : "No file imports it, and it is not a page, route or entry point." };
  });
  const taken = new Map<string, Set<string>>();
  for (const [name, list] of links) if (reached.has(name)) for (const { file, names } of list) if (file) taken.set(file, new Set([...(taken.get(file) ?? []), ...names]));
  const unused = [...reached].filter((name) => !isEntry(name)).flatMap((file) => {
    const names = taken.get(file) ?? new Set();
    const text = files[file]!;
    return names.has("*") ? [] : exported(sources.get(file)!).filter((e) => !names.has(e.name) && text.split(new RegExp(`\\b${e.name}\\b`)).length <= 2).map((e) => ({ file, ...e }));
  });

  const roots = new Set([...links.values()].flat().filter((link) => !link.file).map((link) => link.from.split("/").slice(0, link.from.startsWith("@") ? 2 : 1).join("/")));
  const styles = Object.keys(files).filter((name) => name.endsWith(".css")).map((name) => files[name]).join("\n");
  const byFramework = "next" in (pkg.dependencies ?? {}) ? ["next", "react", "react-dom"] : [];
  const packages = Object.keys(pkg.dependencies ?? {}).filter((name) =>
    !roots.has(name) && !byFramework.includes(name) && !name.startsWith("@types/") && !mentioned.includes(name) && !styles.includes(name))
    .map((name) => ({ name, reason: "Listed in package.json, imported by no file." }));
  return { files: dead, exports: unused, packages: sources.size ? packages : [], lines: dead.reduce((sum, f) => sum + f.lines, 0), reached };
}

function join(base: string, path: string): string {
  const out: string[] = [];
  for (const part of `${base}/${path}`.split("/")) { if (part === "..") out.pop(); else if (part && part !== ".") out.push(part); }
  return out.join("/");
}

/** Tables that no code names and that nothing else in the database uses. */
export function unusedTables(files: Files, reached: Set<string>, statements: Statement[], model: Model): Unreached["tables"] {
  if (!reached.size) return [];
  const code = [...reached].map((name) => files[name]).join("\n");
  const tables = [...model.tables.values()].filter((table) => table.kind === "table" && table.name !== "auth.users");
  return tables.filter((table) => {
    const word = new RegExp(`\\b${table.name.replace(/^.*\./, "")}\\b`, "i");
    const inbound = tables.some((other) => other !== table && other.links.some((link) => link.to === table.name));
    const inSql = statements.some(({ sql }) => /^create\s+(or\s+replace\s+)?(materialized\s+)?(view|function|policy)/i.test(sql) && word.test(sql.replace(/^create\s+policy[\s\S]*?\son\s+\S+/i, "")));
    return !inbound && !inSql && !word.test(code);
  }).map((table) => ({ name: table.name, reason: "No code, view, function or other table names it." }));
}
