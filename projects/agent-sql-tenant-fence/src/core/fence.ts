import type { Policy } from "./policy.ts";
import type { Caller } from "./ports.ts";
import { PATTERNS, TOKEN_LENGTH } from "./redact.ts";

export type Target = { schema: string; filter: boolean };
export const LEDGER: Target = { schema: "ledger", filter: true };

/** Numbers parameters in the order they are first needed; the driver rejects unused ones. */
export class Params {
  readonly values: (string | number | number[])[] = [];
  private readonly seen = new Map<string, number>();
  use(name: string, value: string | number | number[], type: string): string {
    if (!this.seen.has(name)) this.seen.set(name, this.values.push(value));
    return `$${this.seen.get(name)}::${type}`;
  }
}

const quote = (s: string) => `'${s.replaceAll("'", "''")}'`;

export class NoMerchantKey extends Error {}

function rowsOf(table: string, alias: string, depth: number, policy: Policy, caller: Caller, params: Params): string | null {
  const { scope } = policy.tables[table]!;
  if (scope.kind === "shared") return null;
  if (scope.kind === "own") {
    const platform = `${alias}.${scope.platform} = ${params.use("platform", caller.platformId, "int")}`;
    if (!caller.merchantIds) return platform;
    if (!scope.merchant) throw new NoMerchantKey(table);
    return `${platform} AND ${alias}.${scope.merchant} = ANY (${params.use("merchants", caller.merchantIds, "int[]")})`;
  }
  const parent = depth ? `p${depth + 1}` : "p";
  const where = rowsOf(scope.table, parent, depth + 1, policy, caller, params);
  return `${alias}.${scope.column} IN (SELECT ${parent}.id FROM ledger.${scope.table} ${parent} WHERE ${where})`;
}

/**
 * The only way a real table is ever read: this caller's rows, with personal data already replaced.
 *
 * OFFSET 0 is not decoration. Without it the planner may merge the fence into the query and test the
 * agent's own condition first, on other customers' rows, where a division by zero gives a value away.
 */
export function fenceSql(table: string, policy: Policy, caller: Caller, tokenKey: string, target: Target, params: Params): string {
  const where = target.filter ? rowsOf(table, "t", 0, policy, caller, params) : null;
  const columns = Object.entries(policy.tables[table]!.columns).flatMap(([c, cls]) => {
    if (cls === "hide") return [];
    if (cls === "show") return [`t.${c}`];
    if (cls === "token")
      return [`'tok_' || left(encode(sha256(convert_to(${params.use("key", tokenKey, "text")} || lower(t.${c} COLLATE "C"), 'UTF8')), 'hex'), ${TOKEN_LENGTH}) AS ${c}`];
    const cleaned = PATTERNS.reduce((e, p) => `regexp_replace(${e}, ${quote(p.source)}, ${quote(`[${p.name}]`)}, 'gi')`, `t.${c}`);
    return [`${cleaned} AS ${c}`];
  });
  return `SELECT ${columns.join(", ")} FROM ${target.schema}.${table} t${where ? ` WHERE ${where}` : ""} OFFSET 0`;
}
