import ts from "typescript";
import type { Change, Files, Kind } from "./types.ts";

type Found = Omit<Change, "n" | "key" | "file" | "line" | "place"> & { node: ts.Node };

const OPPOSITE: Record<string, string> = { "===": "!==", "!==": "===", "==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">" };
const EDGE: Record<string, string> = { "<": "<=", "<=": "<", ">": ">=", ">=": ">" };
const LOGIC: Record<string, string> = { "&&": "||", "||": "&&" };
const MATH: Record<string, string> = { "+": "-", "-": "+", "*": "/", "/": "*", "%": "*", "+=": "-=", "-=": "+=", "*=": "/=", "/=": "*=" };

export function parse(file: string, source: string): ts.SourceFile {
  return ts.createSourceFile(file, source, ts.ScriptTarget.ES2023, true, /\.(jsx?|tsx)$/.test(file) ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
}

/** For every union of string literals: each name and the next one. A name in two unions counts only inside its own file. */
export function stateNames(files: Files): Map<string, string> {
  const next = new Map<string, string>();
  const shared = new Set<string>();
  for (const [file, source] of Object.entries(files)) {
    for (const statement of parse(file, source).statements) {
      if (!ts.isTypeAliasDeclaration(statement) || !ts.isUnionTypeNode(statement.type)) continue;
      const names = statement.type.types.map((type) => (ts.isLiteralTypeNode(type) && ts.isStringLiteral(type.literal) ? type.literal.text : null));
      if (names.length < 2 || names.includes(null)) continue;
      names.forEach((name, index) => {
        const following = names[(index + 1) % names.length]!;
        next.set(`${file}|${name}`, following);
        if (next.has(`|${name}`)) shared.add(`|${name}`);
        next.set(`|${name}`, following);
      });
    }
  }
  for (const name of shared) next.delete(name);
  return next;
}

export function findChanges(file: string, source: string, states: Map<string, string>): Change[] {
  const tree = parse(file, source);
  const found: Found[] = [];
  const add = (kind: Kind, node: ts.Node, replacement: string, more: Partial<Found> = {}) => {
    const start = more.start ?? node.getStart(tree);
    const end = more.end ?? node.end;
    found.push({ kind, node, start, end, before: source.slice(start, end), after: replacement, replacement, ...more });
  };

  const visit = (node: ts.Node): void => {
    if (ts.isTypeNode(node) || ts.isImportDeclaration(node) || ts.isExportDeclaration(node) || ts.isEnumDeclaration(node)) return;
    if (ts.isBinaryExpression(node)) binary(node);
    else if (ts.isPrefixUnaryExpression(node) && node.operator === ts.SyntaxKind.ExclamationToken) add("boolean", node, node.operand.getText(tree));
    else if (isStep(node)) add("arithmetic", node, swapStep(node.getText(tree)));
    else if (node.kind === ts.SyntaxKind.TrueKeyword) add("boolean", node, "false");
    else if (node.kind === ts.SyntaxKind.FalseKeyword) add("boolean", node, "true");
    else if (ts.isNumericLiteral(node)) number(node);
    else if (ts.isStringLiteral(node)) {
      const other = states.get(`${file}|${node.text}`) ?? states.get(`|${node.text}`);
      if (other !== undefined && !isName(node)) add("state name", node, JSON.stringify(other));
    } else if (ts.isExpressionStatement(node) && isPlainCall(node.expression)) {
      add("removed call", node.expression, "void 0", { after: "(removed)" });
    } else if (isFunction(node) && node.body && ts.isBlock(node.body) && node.body.statements.length > 0 && returnsNothing(node)) {
      const { statements } = node.body;
      add("early return", node.body, "return;", { start: statements[0]!.getStart(tree), end: statements.at(-1)!.end });
    }
    ts.forEachChild(node, visit);
  };

  const binary = (node: ts.BinaryExpression) => {
    const operator = node.operatorToken.getText(tree);
    const swap = (kind: Kind, to: string | undefined) => {
      if (to === undefined) return;
      add(kind, node, source.slice(node.getStart(tree), node.operatorToken.getStart(tree)) + to + source.slice(node.operatorToken.end, node.end));
    };
    swap("boundary", EDGE[operator]);
    swap("comparison", OPPOSITE[operator]);
    swap("boolean", LOGIC[operator]);
    if (!isText(node)) swap("arithmetic", MATH[operator]);
  };

  const number = (node: ts.NumericLiteral) => {
    if (isName(node)) return;
    const text = node.getText(tree);
    const value = Number(text.replaceAll("_", ""));
    const write = (n: number) => (text.includes("_") ? n.toLocaleString("en-US").replaceAll(",", "_") : String(Number(n.toPrecision(15))));
    if (value !== 0) add("constant", node, write(value * 10));
    add("constant", node, write(value + 1));
  };

  visit(tree);
  const seen = new Map<string, number>();
  return found.map(({ node, ...change }, n) => {
    const { place, constant } = placeOf(node, tree);
    const what = change.kind === "early return" ? "early return" : `${flat(change.before)} -> ${flat(change.after)}`;
    const base = `${file} | ${place} | ${what}`;
    const count = (seen.get(base) ?? 0) + 1;
    seen.set(base, count);
    const line = tree.getLineAndCharacterOfPosition(change.start).line + 1;
    return { ...change, file, n, line, place, ...(constant ? { constant } : {}), key: count > 1 ? `${base} | ${count}` : base };
  });
}

export function applyChange(source: string, change: Pick<Change, "start" | "end" | "replacement">): string {
  return source.slice(0, change.start) + change.replacement + source.slice(change.end);
}

const flat = (text: string) => text.replace(/\s+/g, " ");

const isStep = (node: ts.Node): node is ts.PrefixUnaryExpression | ts.PostfixUnaryExpression =>
  (ts.isPrefixUnaryExpression(node) || ts.isPostfixUnaryExpression(node)) &&
  (node.operator === ts.SyntaxKind.PlusPlusToken || node.operator === ts.SyntaxKind.MinusMinusToken);

const swapStep = (text: string) => (text.includes("++") ? text.replace("++", "--") : text.replace("--", "++"));

const isName = (node: ts.Node) => (ts.isPropertyAssignment(node.parent) || ts.isPropertyDeclaration(node.parent)) && node.parent.name === node;

const isPlainCall = (node: ts.Expression): boolean =>
  (ts.isCallExpression(node) && node.expression.kind !== ts.SyntaxKind.SuperKeyword) || (ts.isAwaitExpression(node) && isPlainCall(node.expression));

function isText(node: ts.Expression): boolean {
  if (ts.isStringLiteralLike(node) || ts.isTemplateExpression(node)) return true;
  if (ts.isParenthesizedExpression(node)) return isText(node.expression);
  return ts.isBinaryExpression(node) && (isText(node.left) || isText(node.right));
}

type Fn = ts.FunctionDeclaration | ts.FunctionExpression | ts.ArrowFunction | ts.MethodDeclaration;
export const isFunction = (node: ts.Node): node is Fn =>
  ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isArrowFunction(node) || ts.isMethodDeclaration(node);

export function returnsNothing(node: Fn): boolean {
  if (node.asteriskToken) return false;
  if (node.type) return /^(void|Promise<void>)$/.test(node.type.getText());
  let gives = false;
  const look = (child: ts.Node): void => {
    if (ts.isReturnStatement(child) && child.expression) gives = true;
    if (!isFunction(child)) ts.forEachChild(child, look);
  };
  ts.forEachChild(node.body!, look);
  return !gives;
}

function placeOf(node: ts.Node, tree: ts.SourceFile): { place: string; constant?: string } {
  for (let at: ts.Node | undefined = node; at; at = at.parent) {
    const name = functionName(at);
    if (name) return { place: name };
    if (ts.isVariableDeclaration(at) && at.parent.parent.parent === tree) {
      const constant = at.name.getText(tree);
      const direct = at.initializer === node ? { constant } : {};
      return { place: firstUser(constant, tree) ?? constant, ...direct };
    }
  }
  return { place: "top level" };
}

function functionName(node: ts.Node): string | undefined {
  if (!isFunction(node)) return undefined;
  if (node.name) return node.name.getText();
  return ts.isVariableDeclaration(node.parent) ? node.parent.name.getText() : undefined;
}

function firstUser(constant: string, tree: ts.SourceFile): string | undefined {
  let user: string | undefined;
  const look = (node: ts.Node, inside: string | undefined): void => {
    if (user) return;
    const name = functionName(node) ?? inside;
    if (name && ts.isIdentifier(node) && node.text === constant) user = name;
    else ts.forEachChild(node, (child) => look(child, name));
  };
  look(tree, undefined);
  return user;
}

export function placeAt(tree: ts.SourceFile, position: number): { place: string; constant?: string } {
  let node: ts.Node = tree;
  const down = (child: ts.Node): void => {
    if (child.getStart(tree) <= position && position < child.end) {
      node = child;
      ts.forEachChild(child, down);
    }
  };
  ts.forEachChild(tree, down);
  return placeOf(node, tree);
}
