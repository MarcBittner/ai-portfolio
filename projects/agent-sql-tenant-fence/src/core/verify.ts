import { fenceSql, LEDGER, Params } from "./fence.ts";
import { POSITIONS } from "./grammar.ts";
import type { GuardInput } from "./guard.ts";
import type { Node, SqlParser } from "./ports.ts";

function shape(v: unknown): unknown {
  if (Array.isArray(v)) return v.map(shape);
  if (typeof v !== "object" || v === null) return v;
  return Object.fromEntries(
    Object.entries(v)
      .filter(([k, x]) => !POSITIONS.has(k) && x !== undefined)
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([k, x]) => [k, shape(x)]),
  );
}
// Parameter numbers depend on the order of the tables, so they are compared by type of use only.
const print = (v: unknown) => JSON.stringify(shape(v)).replace(/"ParamRef":\{"number":\d+\}/g, '"ParamRef":{}');

/**
 * Reads the final text again, as PostgreSQL will, and trusts nothing the rewriter remembers. Every real
 * table must sit inside a complete fence, and no parameter may appear outside one.
 */
export function verify(sql: string, expected: Node, input: GuardInput, parser: SqlParser): string | null {
  const statements = parser.parse(sql);
  if (statements.length !== 1) return "it is no longer one statement.";
  if (JSON.stringify(shape(statements[0])) !== JSON.stringify(shape(expected))) return "its text does not mean what was built.";

  const fences = new Set(
    Object.keys(input.policy.tables).flatMap((t) => {
      try {
        return [print(parser.parse(fenceSql(t, input.policy, input.caller, input.tokenKey, LEDGER, new Params()))[0])];
      } catch {
        return [];
      }
    }),
  );

  const look = (v: unknown): string | null => {
    if (Array.isArray(v)) {
      for (const x of v) {
        const p = look(x);
        if (p) return p;
      }
      return null;
    }
    if (typeof v !== "object" || v === null) return null;
    for (const [k, x] of Object.entries(v)) {
      if (k === "RangeSubselect" && fences.has(print((x as { subquery: unknown }).subquery))) continue;
      if (k === "ParamRef") return "a parameter stands outside a fence.";
      if (k === "RangeVar") {
        const { schemaname, relname } = x as { schemaname?: string; relname: string };
        if (schemaname || Object.hasOwn(input.catalog.tables, relname)) return `${relname} is read without a fence.`;
      }
      const p = look(x);
      if (p) return p;
    }
    return null;
  };
  return look(statements[0]);
}
