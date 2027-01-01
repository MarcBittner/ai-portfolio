import { InputError, type FileKey, type Query } from "./types.ts";

export interface Statement {
  sql: string;
  /** comment lines directly in front of the statement */
  lead: string[];
  line: number;
}

/** Splits SQL at semicolons outside strings, quoted names, dollar quotes and comments. */
export function splitSql(text: string): Statement[] {
  const out: Statement[] = [];
  let start = -1;
  let lead: string[] = [];
  let i = 0;
  const lineAt = (at: number) => text.slice(0, at).split("\n").length;
  const push = (end: number) => {
    if (start >= 0) {
      const sql = text.slice(start, end).trim();
      if (sql) out.push({ sql, lead, line: lineAt(start) });
      start = -1;
      lead = [];
    }
  };
  while (i < text.length) {
    const c = text[i];
    const two = text.slice(i, i + 2);
    if (two === "--") {
      let end = text.indexOf("\n", i);
      if (end < 0) end = text.length;
      if (start < 0) lead.push(text.slice(i, end).trim());
      i = end;
      continue;
    }
    if (two === "/*") {
      let depth = 1;
      i += 2;
      while (i < text.length && depth) {
        const t = text.slice(i, i + 2);
        if (t === "/*") depth++;
        if (t === "*/") depth--;
        i += t === "/*" || t === "*/" ? 2 : 1;
      }
      continue;
    }
    // psql lines such as \restrict in a pg_dump file are not SQL
    if (c === "\\" && start < 0) {
      const end = text.indexOf("\n", i);
      i = end < 0 ? text.length : end;
      continue;
    }
    if (c === ";") {
      push(i);
      i++;
      continue;
    }
    if (start < 0 && !/\s/.test(c)) start = i;
    if (c === "'" || c === '"') {
      const escapes = c === "'" && /(^|[^\w])e$/i.test(text.slice(Math.max(0, i - 2), i));
      i++;
      while (i < text.length) {
        if (escapes && text[i] === "\\") i += 2;
        else if (text[i] === c && text[i + 1] === c) i += 2;
        else if (text[i] === c) break;
        else i++;
      }
      i++;
      continue;
    }
    if (c === "$" && !/[\w$]/.test(text[i - 1] ?? "")) {
      const tag = /^\$([A-Za-z_]\w*)?\$/.exec(text.slice(i, i + 70))?.[0];
      if (tag) {
        const end = text.indexOf(tag, i + tag.length);
        i = end < 0 ? text.length : end + tag.length;
        continue;
      }
    }
    i++;
  }
  push(text.length);
  return out;
}

const SESSION = /^(begin|commit|rollback|start\s+transaction|end|abort|savepoint|release|prepare|deallocate|execute|discard|vacuum)\b/i;

export function refuseSessionControl(file: FileKey, s: Statement): void {
  const word = SESSION.exec(s.sql)?.[0];
  if (word)
    throw new InputError(file, `${word.toUpperCase()} cannot be rehearsed: the whole rehearsal is one transaction.`, s.line);
}

export interface MigrationFile {
  name: string;
  statements: Statement[];
}

/** Flyway order: V9 before V42 before V42.1. Files without a version keep their place at the end. */
export function flywayOrder(a: string, b: string): number {
  const parts = (n: string) => /^V([\d._]+?)__/.exec(n)?.[1].split(/[._]/).map(Number) ?? [Infinity];
  const [x, y] = [parts(a), parts(b)];
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] ?? 0) - (y[i] ?? 0);
    if (d) return Number.isNaN(d) ? 0 : d;
  }
  return 0;
}

export function parseMigrations(text: string): MigrationFile[] {
  const lines = text.split("\n");
  const files: { name: string; from: number; body: string[] }[] = [];
  let current = { name: "the migration", from: 0, body: [] as string[] };
  lines.forEach((l, i) => {
    const name = /^--\s*file:\s*(\S+)\s*$/.exec(l)?.[1];
    if (name) {
      files.push(current);
      current = { name, from: i + 1, body: [] };
    } else current.body.push(l);
  });
  files.push(current);
  const out = files
    .map((f) => ({
      name: f.name,
      statements: splitSql(f.body.join("\n")).map((s) => ({ ...s, line: s.line + f.from })),
    }))
    .filter((f) => f.statements.length);
  for (const f of out) for (const s of f.statements) refuseSessionControl("migrations", s);
  const names = out.map((f) => f.name);
  const twice = names.find((n, i) => names.indexOf(n) !== i);
  if (twice) throw new InputError("migrations", `${twice} appears twice.`);
  return out.sort((a, b) => flywayOrder(a.name, b.name));
}

export function parseQueries(file: "runningQueries" | "candidateQueries", text: string): Query[] {
  return splitSql(text).map((s) => {
    const label = s.lead.map((l) => /^--\s*([\w.-]+)\s*:\s*(\S.*)$/.exec(l)).findLast(Boolean);
    if (!label)
      throw new InputError(file, "Put a line such as `-- intel-api: list indicators` above this statement, so it is clear which workload sends it.", s.line);
    refuseSessionControl(file, s);
    return { workload: label[1], name: label[2].trim(), sql: s.sql, line: s.line };
  });
}
