import { loadModule, parseSync } from "libpg-query";
import { InputError } from "./types.js";

await loadModule();

const FUNCTIONS = new Set(
  `count sum min max avg bool_and bool_or array_agg json_agg jsonb_agg string_agg now lower upper length abs round ceil floor mod
   jsonb_build_object to_jsonb jsonb_array_length date_trunc extract date_part row_number rank gen_random_uuid make_interval
   int4range daterange tstzrange lower_inc upper_inc hashtext pg_advisory_xact_lock pg_try_advisory_xact_lock`.split(/\s+/),
);
const HANDLER = new Set(["SelectStmt", "InsertStmt", "UpdateStmt", "DeleteStmt", "LockStmt"]);
const SETUP = new Set(["CreateStmt", "IndexStmt", "AlterTableStmt", "InsertStmt", "UpdateStmt"]);
const RULE = new Set(["SelectStmt"]);

function walk(node: unknown, visit: (kind: string, value: any) => void): void {
  if (Array.isArray(node)) return node.forEach((n) => walk(n, visit));
  if (!node || typeof node !== "object") return;
  for (const [kind, value] of Object.entries(node)) {
    visit(kind, value);
    walk(value, visit);
  }
}

export interface Statement {
  kind: string;
  sql: string;
}

function parse(sql: string, allowed: Set<string>, where: string): Statement[] {
  if (sql.length > 20_000) throw new InputError(`${where} is longer than 20,000 characters.`);
  let tree: any;
  try {
    tree = parseSync(sql);
  } catch (e) {
    throw new InputError(`${where}: ${(e as Error).message}`);
  }
  const bytes = Buffer.from(sql);
  return (tree.stmts ?? []).map((s: any) => {
    const kind = Object.keys(s.stmt)[0];
    if (!allowed.has(kind)) {
      const list = [...allowed].map((k) => k.replace("Stmt", "").replace(/(?<=[a-z])(?=[A-Z])/g, " ").toUpperCase()).join(", ");
      throw new InputError(`${where}: ${kind.replace("Stmt", "").toUpperCase()} is not allowed here. Allowed: ${list}.`);
    }
    walk(s.stmt, (k, v) => {
      if (k === "FuncCall") {
        const name = v.funcname.map((n: any) => n.String.sval).filter((n: string) => n !== "pg_catalog").join(".");
        if (!FUNCTIONS.has(name)) throw new InputError(`${where}: the function ${name} is not allowed here.`);
      }
      const relation = k === "RangeVar" || k === "relation" ? v : undefined;
      if (relation && (relation.schemaname || /^pg_/.test(relation.relname ?? ""))) {
        throw new InputError(`${where}: system tables and other schemas are not allowed here.`);
      }
      if (k === "withClause" && v.recursive) throw new InputError(`${where}: WITH RECURSIVE is not allowed here.`);
      if (k === "intoClause") throw new InputError(`${where}: SELECT INTO is not allowed here.`);
      if (k === "tablespacename" && v) throw new InputError(`${where}: tablespaces are not allowed here.`);
    });
    const from = s.stmt_location ?? 0;
    return { kind, sql: bytes.subarray(from, s.stmt_len ? from + s.stmt_len : undefined).toString().trim() };
  });
}

export function parseSetup(sql: string): Statement[] {
  const statements = parse(sql, SETUP, "Tables and rows");
  if (!statements.some((s) => s.kind === "CreateStmt")) throw new InputError("Tables and rows: create at least one table.");
  return statements;
}

export interface Rule {
  name: string;
  sql: string;
}

export function parseRules(sql: string): Rule[] {
  const rules = parse(sql, RULE, "Rules").map((s, i) => ({
    name: s.sql.match(/^\s*--\s*(.+)$/m)?.[1].trim() ?? `Rule ${i + 1}`,
    sql: s.sql,
  }));
  if (!rules.length) throw new InputError("Rules: write at least one rule, a SELECT that returns the rows that must not exist.");
  if (rules.length > 8) throw new InputError("Rules: at most 8 rules.");
  return rules;
}

export function checkHandlerSql(sql: unknown): void {
  if (typeof sql !== "string") throw new InputError("Handler: query needs the SQL as a string.");
  const statements = parse(sql, HANDLER, "Handler");
  if (statements.length !== 1) throw new InputError("Handler: send one statement in each query.");
}
