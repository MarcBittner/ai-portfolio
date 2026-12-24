import { loadModule, parseSync } from "libpg-query";
import { deparseSync } from "pgsql-deparser";
import type { Node, SqlParser } from "../core/ports.ts";

await loadModule();

export const parser: SqlParser = {
  parse: (sql) => ((parseSync(sql) as { stmts?: { stmt: Node }[] }).stmts ?? []).map((s) => s.stmt),
  print: (statement) => deparseSync({ version: 170007, stmts: [{ stmt: statement }] } as never).replace(/;\s*$/, ""),
};
