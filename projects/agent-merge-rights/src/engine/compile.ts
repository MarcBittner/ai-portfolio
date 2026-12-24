import ts from "typescript";
import { findChanges, isFunction, parse, stateNames } from "./changes.ts";
import { isCode, isTest, isTestSupport } from "./paths.ts";
import type { Change, CompiledSource, Files, Module, Program } from "./types.ts";

const NOT_RUN = new Set([
  ts.SyntaxKind.ImportDeclaration, ts.SyntaxKind.ExportDeclaration, ts.SyntaxKind.InterfaceDeclaration, ts.SyntaxKind.TypeAliasDeclaration,
  ts.SyntaxKind.FunctionDeclaration, ts.SyntaxKind.EmptyStatement, ts.SyntaxKind.Block,
]);

function toScript(file: string, text: string): string {
  return ts.transpileModule(text, {
    fileName: file,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true, ignoreDeprecations: "6.0" },
  }).outputText;
}

/** The compiler repairs a syntax error in silence. A real test run stops there, so this one has to stop too. */
function syntaxError(file: string, source: string): string | null {
  const tree = parse(file, source) as ts.SourceFile & { parseDiagnostics: ts.DiagnosticWithLocation[] };
  const first = tree.parseDiagnostics[0];
  if (!first) return null;
  return `${file}, line ${tree.getLineAndCharacterOfPosition(first.start).line + 1}: ${ts.flattenDiagnosticMessageText(first.messageText, " ")}`;
}

const stop = (error: string) => `throw new SyntaxError(${JSON.stringify(error)});`;

function compilePlain(file: string, source: string): string {
  const error = syntaxError(file, source);
  return error ? stop(error) : toScript(file, source);
}

/** One compilation with every change inside: `$.m(n)` is the switch of change n, `$.s(line)` counts a line. */
export function compileSource(file: string, source: string, states: Map<string, string>): CompiledSource {
  const error = syntaxError(file, source);
  if (error) return { file, code: stop(error), changes: [], lines: [], error };
  const changes = findChanges(file, source, states);
  const tree = parse(file, source);
  const lines = new Set<number>();
  const early = new Map(changes.filter((change) => change.kind === "early return").map((change) => [change.start, change]));
  const bySpan = new Map<string, Change[]>();
  for (const change of changes) {
    if (change.kind === "early return") continue;
    const span = `${change.start}-${change.end}`;
    bySpan.set(span, [...(bySpan.get(span) ?? []), change]);
  }

  const count = (statement: ts.Statement): string => {
    if (NOT_RUN.has(statement.kind) || (ts.isExpressionStatement(statement) && ts.isStringLiteral(statement.expression))) return "";
    const line = tree.getLineAndCharacterOfPosition(statement.getStart(tree)).line + 1;
    lines.add(line);
    return `;$.s(${line});`;
  };

  const write = (node: ts.Node): string => {
    const start = node.getStart(tree);
    let text = "";
    let at = start;
    ts.forEachChild(node, (child) => {
      const from = child.getStart(tree);
      if (from < at || child.end === from) return;
      text += source.slice(at, from) + write(child);
      at = child.end;
    });
    text += source.slice(at, node.end);
    const span = `${start}-${node.end}`;
    const here = ts.isTypeNode(node) ? undefined : bySpan.get(span);
    if (here) {
      bySpan.delete(span);
      text = `(${here.map((change) => `$.m(${change.n})?(${change.replacement}):`).join("")}(${text}))`;
    }
    if (ts.isStatement(node) && node.parent) {
      const { parent } = node;
      if (ts.isSourceFile(parent) || ts.isBlock(parent) || ts.isCaseOrDefaultClause(parent)) {
        const stop = ts.isBlock(parent) && isFunction(parent.parent) && parent.statements[0] === node ? early.get(start) : undefined;
        text = (stop ? `if($.m(${stop.n}))return;` : "") + count(node) + text;
      } else if (!ts.isBlock(node) && !ts.isLabeledStatement(parent)) {
        text = `{${count(node)}${text}}`;
      }
    }
    return text;
  };

  const head = source.slice(0, tree.getStart(tree));
  return { file, code: toScript(file, head + write(tree)), changes, lines: [...lines].sort((a, b) => a - b) };
}

/** `vi.mock` has to run before the imports, as in Vitest. */
export function compileTest(file: string, source: string): string {
  const error = syntaxError(file, source);
  if (error) return stop(error);
  const tree = parse(file, source);
  const isVitest = (node: ts.Statement) => ts.isImportDeclaration(node) && /["']vitest["']/.test(node.moduleSpecifier.getText(tree));
  const isEarly = (node: ts.Statement) => !ts.isImportDeclaration(node) && /^(const [^=]+=\s*)?vi\.(mock|hoisted)\(/.test(node.getText(tree));
  const texts = (nodes: ts.Statement[]) => nodes.map((node) => node.getText(tree)).join("\n");
  const early = tree.statements.filter(isEarly);
  if (early.length === 0) return toScript(file, source);
  const rest = tree.statements.filter((node) => !isVitest(node) && !isEarly(node));
  return toScript(file, `${texts(tree.statements.filter(isVitest))}\n${texts(early)}\nawait vi.mocksReady();\n${texts(rest)}\nexport {};`);
}

const kept = new Map<string, CompiledSource | string>();
function once<T extends CompiledSource | string>(key: string, make: () => T): T {
  const known = kept.get(key);
  if (known !== undefined) return known as T;
  if (kept.size > 500) kept.clear();
  const made = make();
  kept.set(key, made);
  return made;
}

/** `only` limits which files are changed. The others are compiled as they are, because tests import across parts. */
export function compileProject(files: Files, only?: string[]): Program {
  const code = Object.entries(files).filter(([path]) => isCode(path));
  const sources = code.filter(([path]) => !isTestSupport(path));
  const states = stateNames(Object.fromEntries(sources));
  const stateKey = JSON.stringify([...states]);
  const program: Program = { modules: [], changes: [], lines: {}, broken: [] };
  for (const [file, source] of code) {
    if (only && !only.includes(file) && !isTestSupport(file)) {
      program.modules.push({ file, test: false, code: once(`plain\0${file}\0${source}`, () => compilePlain(file, source)) });
      continue;
    }
    if (isTestSupport(file)) {
      const compiled: Module = { file, test: isTest(file), code: once(`test\0${file}\0${source}`, () => compileTest(file, source)) };
      program.modules.push(compiled);
      continue;
    }
    const compiled = once(`${stateKey}\0${file}\0${source}`, () => compileSource(file, source, states));
    program.modules.push({ file, code: compiled.code, test: false });
    program.lines[file] = compiled.lines;
    if (compiled.error) program.broken.push({ file, error: `SyntaxError: ${compiled.error}` });
    program.changes.push(...compiled.changes);
  }
  return program;
}
