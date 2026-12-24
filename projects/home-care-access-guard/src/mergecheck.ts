import ts from "typescript";

export type Finding = { rule: string; line: number; code: string; fix: string; accepted?: string };

export const RULES: Record<string, string> = {
  "route-without-permission": "Declare requires(\"action\"), or open(\"reason\") for a route meant to be public.",
  "read-around-the-guard": "Read through ScopedStore so the agency and caregiver checks run.",
  "sql-built-from-input": "Pass values as query parameters, not as part of the SQL text.",
  "secret-in-code": "Load it from the secret store or the environment, and rotate the one that was typed in.",
  "model-picks-the-tool": "Look the tool up in an allowed list and run it through the guard.",
  "private-data-in-log": "Log the record id, not the door code, care note or birth date.",
};

const SECRET_VALUE = /^(sk_live_|sk-|AKIA|ghp_|xox[bp]-)[A-Za-z0-9_-]{8,}/;
const SECRET_NAME = /(secret|token|password|api_?key)$/i;
const PRIVATE = /\b(doorCode|careNote|diagnosis|dateOfBirth)\b/;

export function check(source: string): { findings: Finding[]; blocked: boolean } {
  const file = ts.createSourceFile("change.ts", source, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
  const lines = source.split("\n");
  const findings: Finding[] = [];

  function add(rule: string, node: ts.Node) {
    const line = file.getLineAndCharacterOfPosition(node.getStart()).line;
    if (findings.some((f) => f.rule === rule && f.line === line + 1)) return;
    const accepted = /\/\/\s*guard-ok:\s*(\S.*)$/.exec(lines[line - 1] ?? "")?.[1];
    findings.push({ rule, line: line + 1, code: lines[line].trim(), fix: RULES[rule], accepted });
  }

  const builtText = (n: ts.Node): boolean =>
    ts.isTemplateExpression(n) || (ts.isBinaryExpression(n) && n.operatorToken.kind === ts.SyntaxKind.PlusToken && !(ts.isStringLiteral(n.left) && ts.isStringLiteral(n.right)));

  function visit(node: ts.Node) {
    if (ts.isCallExpression(node)) {
      const callee = node.expression.getText();
      if (/(^|\.)route$/.test(callee) && !node.arguments.some((a) => ts.isCallExpression(a) && /^(requires|open)$/.test(a.expression.getText())))
        add("route-without-permission", node);
      if (/\.(query|execute)$/.test(callee) && node.arguments[0] && builtText(node.arguments[0])) add("sql-built-from-input", node);
      if (ts.isElementAccessExpression(node.expression) && /tools/i.test(node.expression.expression.getText()) && !ts.isStringLiteral(node.expression.argumentExpression))
        add("model-picks-the-tool", node);
      if (/^(console|log|logger)\./.test(callee) && node.arguments.some((a) => !ts.isStringLiteralLike(a) && PRIVATE.test(a.getText())))
        add("private-data-in-log", node);
    }
    if (ts.isPropertyAccessExpression(node) && /^(tables|db|t)$/.test(node.expression.getText()) && /^(people|clients|visits)$/.test(node.name.text))
      add("read-around-the-guard", node);
    if (ts.isVariableDeclaration(node) && ts.isObjectBindingPattern(node.name) && /^(tables|db|t)$/.test(node.initializer?.getText() ?? "") &&
      node.name.elements.some((e) => /^(people|clients|visits)$/.test((e.propertyName ?? e.name).getText())))
      add("read-around-the-guard", node);
    if (ts.isStringLiteralLike(node)) {
      const holder = node.parent;
      const name = ts.isVariableDeclaration(holder) || ts.isPropertyAssignment(holder) ? holder.name.getText() : "";
      if (SECRET_VALUE.test(node.text) || (SECRET_NAME.test(name) && node.text.length >= 8)) add("secret-in-code", node);
    }
    ts.forEachChild(node, visit);
  }

  visit(file);
  findings.sort((a, b) => a.line - b.line);
  return { findings, blocked: findings.some((f) => !f.accepted) };
}
