import { z } from "zod";

const ident = z.string().regex(/^[a-z_][a-z0-9_]{0,62}$/, "use a plain lower-case name");

export const ColumnClass = z.enum(["show", "token", "scrub", "hide"]);
export type ColumnClass = z.infer<typeof ColumnClass>;

export const Scope = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("own"), platform: ident, merchant: ident.nullable() }).strict(),
  z.object({ kind: z.literal("via"), column: ident, table: ident }).strict(),
  z.object({ kind: z.literal("shared") }).strict(),
]);
export type Scope = z.infer<typeof Scope>;

export const TablePolicy = z.object({ scope: Scope, columns: z.record(ident, ColumnClass) }).strict();
export type TablePolicy = z.infer<typeof TablePolicy>;

export const Policy = z
  .object({ tables: z.record(ident, TablePolicy).refine((t) => Object.keys(t).length <= 40, "at most 40 tables") })
  .strict();
export type Policy = z.infer<typeof Policy>;

export type CatalogColumn = { type: string; readable: boolean };
export type ForeignKey = { column: string; table: string };
/** What the database itself says, read from its system tables. The policy is checked against this. */
export type Catalog = { tables: Record<string, { columns: Record<string, CatalogColumn>; foreignKeys: ForeignKey[] }> };

export const TENANT_ROOT = "platforms";
export const MERCHANT_TABLE = "merchants";

export type PolicyIssue = { level: "block" | "warn"; table: string; column?: string; message: string };

const TEXT = /^(text|character varying)$/;

/** Every foreign-key path is followed, so a table counts as customer data even when it has no platform column. */
export function belongsToTenant(table: string, catalog: Catalog, seen = new Set<string>()): boolean {
  if (table === TENANT_ROOT) return true;
  if (seen.has(table)) return false;
  seen.add(table);
  const t = catalog.tables[table];
  if (!t) return false;
  if ("platform_id" in t.columns || "merchant_id" in t.columns) return true;
  return t.foreignKeys.some((fk) => belongsToTenant(fk.table, catalog, seen));
}

export function checkPolicy(policy: Policy, catalog: Catalog): PolicyIssue[] {
  const issues: PolicyIssue[] = [];
  for (const [name, t] of Object.entries(policy.tables)) {
    const block = (message: string, column?: string) => issues.push({ level: "block", table: name, message, ...(column ? { column } : {}) });
    const real = catalog.tables[name];
    if (!real) {
      block(`${name} is in the policy but not in the database.`);
      continue;
    }
    const pointsAt = (column: string, table: string) =>
      (name === table && column === "id") || real.foreignKeys.some((fk) => fk.column === column && fk.table === table);

    if (t.scope.kind === "shared" && belongsToTenant(name, catalog))
      block(`${name} is marked shared, but its keys lead to ${TENANT_ROOT}. It holds customer data.`);
    if (t.scope.kind === "own") {
      if (!pointsAt(t.scope.platform, TENANT_ROOT)) block(`${name}.${t.scope.platform} is not a key to ${TENANT_ROOT}.`, t.scope.platform);
      if (t.scope.merchant && !pointsAt(t.scope.merchant, MERCHANT_TABLE))
        block(`${name}.${t.scope.merchant} is not a key to ${MERCHANT_TABLE}.`, t.scope.merchant);
      const merchantKey = real.foreignKeys.find((fk) => fk.table === MERCHANT_TABLE);
      if (!t.scope.merchant && merchantKey) block(`${name} has a merchant key (${merchantKey.column}) that the policy does not use.`);
    }
    if (t.scope.kind === "via" && (t.scope.table === name || !pointsAt(t.scope.column, t.scope.table)))
      block(`${name}.${t.scope.column} is not a key to ${t.scope.table}.`, t.scope.column);

    for (const [column, cls] of Object.entries(t.columns)) {
      const c = real.columns[column];
      if (!c) block(`${name}.${column} is in the policy but not in the database.`, column);
      else if (cls !== "hide" && !c.readable) block(`${name}.${column} may not be opened: the agent's database role has no right to read it.`, column);
      else if ((cls === "token" || cls === "scrub") && !TEXT.test(c.type)) block(`${name}.${column} is ${c.type}. Only text can be set to "${cls}".`, column);
    }
    for (const column of Object.keys(real.columns))
      if (!(column in t.columns))
        issues.push({ level: "warn", table: name, column, message: `${name}.${column} exists in the database but nobody has classified it. Agents cannot see it.` });
  }

  // A child is only as safe as the table it reaches the platform through.
  const blocked = new Set(issues.filter((i) => i.level === "block").map((i) => i.table));
  for (const name of Object.keys(policy.tables)) {
    if (blocked.has(name)) continue;
    const seen = new Set([name]);
    for (let s = policy.tables[name]!.scope; s.kind !== "own"; ) {
      if (s.kind === "shared") {
        if (seen.size > 1) issues.push({ level: "block", table: name, message: `${name} reaches its platform through a shared table.` });
        break;
      }
      const parent = policy.tables[s.table];
      if (!parent || seen.has(s.table) || blocked.has(s.table)) {
        issues.push({ level: "block", table: name, message: `${name} reaches its platform through ${s.table}, which is ${parent ? "not usable" : "not in the policy"}.` });
        break;
      }
      seen.add(s.table);
      s = parent.scope;
    }
  }
  return issues;
}
