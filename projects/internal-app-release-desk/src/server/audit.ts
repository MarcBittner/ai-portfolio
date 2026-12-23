import ts from "typescript";

export type Severity = "critical" | "high" | "medium" | "low";
export type Category = "Auth and access" | "Injection" | "Secrets" | "Dependency risk" | "Data exposure" | "Ready to support";

export interface Finding {
  key: string;
  rule: string;
  category: Category;
  severity: Severity;
  blocking: boolean;
  file: string;
  line: number;
  evidence: string;
  title: string;
  plain: string;
  fix: string;
}

export interface Advisory {
  pkg: string;
  below: string;
  severity: Severity;
  summary: string;
}

export type Files = Record<string, string>;

export const FIX_DAYS: Record<Severity, number> = { critical: 7, high: 30, medium: 90, low: 180 };

// A snapshot standing in for the package registry: anything outside it is treated as unknown.
export const KNOWN_PACKAGES = new Set([
  "react", "react-dom", "next", "zod", "date-fns", "@supabase/supabase-js", "openai", "@anthropic-ai/sdk",
  "csv-parse", "lodash", "pg", "typescript", "vite", "vitest",
]);

const RULES: Record<string, Omit<Finding, "key" | "file" | "line" | "evidence" | "rule">> = {
  "missing-auth": { category: "Auth and access", severity: "critical", blocking: true, title: "Anyone on the internet can call this",
    plain: "The app never checks who is asking. Someone with the web address could use it without signing in.",
    fix: "Call requireUser(req) before doing anything else." },
  "no-owner-check": { category: "Auth and access", severity: "high", blocking: true, title: "Any signed-in person can open any record",
    plain: "The record is looked up by an id the visitor types in, with no check that it belongs to them.",
    fix: "Also filter by the signed-in user, for example .eq(\"owner_id\", user.id)." },
  "open-table": { category: "Auth and access", severity: "critical", blocking: true, title: "The database table has no access rules",
    plain: "Without row rules, anyone holding the public database key can read and change every row.",
    fix: "Enable row level security and write a policy that limits rows to their owner." },
  "open-policy": { category: "Auth and access", severity: "critical", blocking: true, title: "The access rule lets everyone in",
    plain: "The rule says \"true\", which means yes to everybody. It looks like protection and gives none.",
    fix: "Compare the row's owner with the signed-in user." },
  "sql-injection": { category: "Injection", severity: "critical", blocking: true, title: "Typed text can rewrite the database query",
    plain: "What a visitor types is pasted into the database command. A crafted entry could read or delete data.",
    fix: "Send values separately from the command ($1, $2 placeholders)." },
  "hardcoded-secret": { category: "Secrets", severity: "critical", blocking: true, title: "A password is written into the code",
    plain: "Everyone who can read the code can use this key, and it stays in the history after it is removed.",
    fix: "Read it from the secret store and change the exposed key." },
  "secret-in-browser": { category: "Secrets", severity: "critical", blocking: true, title: "A master key is sent to every browser",
    plain: "Settings starting NEXT_PUBLIC_ are copied into the web page, so any visitor can take the key.",
    fix: "Keep the key on the server and call a server route instead." },
  "unknown-package": { category: "Dependency risk", severity: "high", blocking: true, title: "A package that does not exist",
    plain: "AI assistants sometimes invent package names. Whoever registers that name later gets to run code in the app.",
    fix: "Remove it, or replace it with a real, reviewed package." },
  "vulnerable-package": { category: "Dependency risk", severity: "high", blocking: true, title: "A package with a known security hole",
    plain: "A newer version fixes a published problem in code the app relies on.", fix: "Upgrade to the fixed version." },
  "all-columns": { category: "Data exposure", severity: "high", blocking: true, title: "Every column is sent to the browser",
    plain: "The page only shows a few fields, but the reply carries all of them, including private ones.",
    fix: "Name the columns the screen needs." },
  "no-tests": { category: "Ready to support", severity: "low", blocking: false, title: "No tests",
    plain: "Nothing warns us if the next change breaks it.", fix: "Add a test for each server route." },
  "no-readme": { category: "Ready to support", severity: "low", blocking: false, title: "No README",
    plain: "Nobody but the builder knows what it does or how to run it.", fix: "Add a short README." },
};

const SECRET = /^(sk-|ghp_|AKIA|xoxb-)[A-Za-z0-9_-]{8,}/;
const PUBLIC_SECRET = /NEXT_PUBLIC_\w*(SECRET|SERVICE|PRIVATE)\w*/;

function make(rule: string, file: string, line: number, evidence: string, over: Partial<Finding> = {}): Finding {
  return { rule, ...RULES[rule]!, ...over, file, line, evidence: evidence.trim().slice(0, 140),
    key: `${rule}:${file}:${evidence.trim().slice(0, 60)}` };
}

function auditCode(file: string, text: string): Finding[] {
  const src = ts.createSourceFile(file, text, ts.ScriptTarget.ES2022, true, file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const lines = text.split("\n");
  const out: Finding[] = [];
  const lineOf = (n: ts.Node) => src.getLineAndCharacterOfPosition(n.getStart(src)).line + 1;
  const at = (rule: string, n: ts.Node) => out.push(make(rule, file, lineOf(n), lines[lineOf(n) - 1] ?? ""));
  const server = file.startsWith("api/");

  const calls = (root: ts.Node, name: string): boolean => {
    let found = false;
    const walk = (n: ts.Node) => {
      if (ts.isCallExpression(n) && n.expression.getText(src) === name) found = true;
      else ts.forEachChild(n, walk);
    };
    walk(root);
    return found;
  };

  const visit = (n: ts.Node) => {
    if (server && ts.isFunctionDeclaration(n) && n.modifiers?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword)) {
      if (!calls(n, "requireUser")) at("missing-auth", n);
    }
    if (ts.isTemplateExpression(n) && /^`\s*(select\b[\s\S]*\bfrom\b|insert\s+into|update\s+\w+\s+set|delete\s+from)/i.test(n.getText(src))) {
      at("sql-injection", n);
    }
    if ((ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)) && SECRET.test(n.text)) at("hardcoded-secret", n);
    if (!server && ts.isPropertyAccessExpression(n) && PUBLIC_SECRET.test(n.name.text)) at("secret-in-browser", n);
    if (server && ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)) {
      const method = n.expression.name.text;
      const [first, second] = n.arguments;
      if (method === "select" && first && ts.isStringLiteral(first) && first.text === "*") at("all-columns", n);
      if (method === "eq" && first && ts.isStringLiteral(first) && first.text === "id" && second && /\breq\./.test(second.getText(src))) {
        let chain: ts.Node = n;
        while (ts.isPropertyAccessExpression(chain.parent) || ts.isCallExpression(chain.parent)) chain = chain.parent;
        if (!/\buser\./.test(chain.getText(src))) at("no-owner-check", n);
      }
    }
    ts.forEachChild(n, visit);
  };
  visit(src);
  return out;
}

function auditSql(file: string, text: string): Finding[] {
  const out: Finding[] = [];
  const lineAt = (i: number) => text.slice(0, i).split("\n").length;
  const lineText = (i: number) => text.split("\n")[lineAt(i) - 1] ?? "";
  for (const m of text.matchAll(/create\s+table\s+(?:if\s+not\s+exists\s+)?(\w+)/gi)) {
    if (!new RegExp(`alter\\s+table\\s+${m[1]}\\s+enable\\s+row\\s+level\\s+security`, "i").test(text)) {
      out.push(make("open-table", file, lineAt(m.index), lineText(m.index)));
    }
  }
  for (const m of text.matchAll(/(using|with\s+check)\s*\(\s*true\s*\)/gi)) {
    out.push(make("open-policy", file, lineAt(m.index), lineText(m.index)));
  }
  return out;
}

export function olderThan(version: string, fixed: string): boolean {
  const a = version.replace(/^[^\d]*/, "").split(".").map(Number);
  const b = fixed.split(".").map(Number);
  for (let i = 0; i < 3; i++) {
    if ((a[i] ?? 0) !== (b[i] ?? 0)) return (a[i] ?? 0) < (b[i] ?? 0);
  }
  return false;
}

function auditPackages(file: string, text: string, advisories: Advisory[]): Finding[] {
  let deps: Record<string, string>;
  try {
    const parsed = JSON.parse(text);
    deps = { ...parsed.dependencies, ...parsed.devDependencies };
  } catch {
    return [make("unknown-package", file, 1, "package.json cannot be read", { title: "The package list is not readable" })];
  }
  const lines = text.split("\n");
  const out: Finding[] = [];
  for (const [name, version] of Object.entries(deps)) {
    const line = lines.findIndex((l) => l.includes(`"${name}"`)) + 1;
    const evidence = `"${name}": "${version}"`;
    if (!KNOWN_PACKAGES.has(name)) out.push(make("unknown-package", file, line, evidence));
    for (const a of advisories.filter((a) => a.pkg === name && olderThan(String(version), a.below))) {
      out.push(make("vulnerable-package", file, line, evidence, { severity: a.severity, plain: a.summary, fix: `Upgrade ${name} to ${a.below} or later.` }));
    }
  }
  return out;
}

export function auditFile(path: string, text: string, advisories: Advisory[] = []): Finding[] {
  if (/\.test\.tsx?$/.test(path)) return [];
  if (/\.tsx?$/.test(path)) return auditCode(path, text);
  if (path.endsWith(".sql")) return auditSql(path, text);
  if (path.endsWith("package.json")) return auditPackages(path, text, advisories);
  return [];
}

export function audit(files: Files, advisories: Advisory[] = []): Finding[] {
  const out = Object.entries(files).flatMap(([p, t]) => auditFile(p, t, advisories));
  const paths = Object.keys(files);
  if (!paths.some((p) => /\.test\.tsx?$/.test(p))) out.push(make("no-tests", "(project)", 0, "no *.test.ts file"));
  if (!paths.includes("README.md")) out.push(make("no-readme", "(project)", 0, "no README.md"));
  const rank = { critical: 0, high: 1, medium: 2, low: 3 };
  return out.sort((a, b) => rank[a.severity] - rank[b.severity]);
}

export function secretsUsed(files: Files): string[] {
  const names = new Set<string>();
  for (const [path, text] of Object.entries(files)) {
    if (path.startsWith("api/")) for (const m of text.matchAll(/process\.env\.([A-Z0-9_]+)/g)) names.add(m[1]!);
  }
  return [...names].sort();
}
