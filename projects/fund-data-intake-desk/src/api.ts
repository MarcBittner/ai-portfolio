import { buildSchema, execute, parse, validate, visit, visitWithTypeInfo, TypeInfo, specifiedRules, type ExecutionResult } from "graphql";
import type pg from "pg";
import { audit, scoped, type Ctx } from "./db.js";

export const schema = buildSchema(`
  type Query {
    "Funds of the signed-in client. Row-level security hides every other client."
    funds: [Fund!]!
  }
  type Fund {
    id: ID!
    name: String!
    paidInUsd: Float!
    distributedUsd: Float!
    navUsd: Float!
    dpi: Float
    tvpi: Float
    cashflows: [Cashflow!]!
  }
  type Cashflow {
    txnId: ID!
    date: String!
    kind: String!
    currency: String!
    amount: Float!
    amountUsd: Float!
    usd: Float! @deprecated(reason: "Use amountUsd. Removed in the next version.")
    investor: String!
    revision: Int!
  }
`);

export async function funds(c: pg.PoolClient, ctx: Ctx) {
  const rows = (await c.query(
    `SELECT f.id, f.name, f.nav_usd::float8 AS nav,
       coalesce(sum(cf.amount_usd) FILTER (WHERE cf.kind = 'call'), 0)::float8 AS paid,
       coalesce(sum(cf.amount_usd) FILTER (WHERE cf.kind = 'distribution'), 0)::float8 AS dist
     FROM funds f LEFT JOIN cashflows cf ON cf.fund_id = f.id GROUP BY f.id ORDER BY f.id`,
  )).rows;
  const ratio = (n: number, d: number) => (d ? Math.round((n / d) * 1000) / 1000 : null);
  return rows.map((r) => ({
    id: r.id, name: r.name, paidInUsd: r.paid, distributedUsd: r.dist, navUsd: r.nav,
    dpi: ratio(r.dist, r.paid), tvpi: ratio(r.dist + r.nav, r.paid),
    cashflows: () => cashflows(c, ctx, r.id),
  }));
}

export async function cashflows(c: pg.PoolClient, ctx: Ctx, fund: string) {
  // The agent role has no grant on investors.name, so it can only ever receive the reference.
  const who = ctx.role === "agent" ? "i.ref" : "CASE WHEN i.erased_at IS NULL THEN i.name ELSE i.ref || ' (erased)' END";
  return (await c.query(
    `SELECT cf.txn_id AS "txnId", cf.on_date AS date, cf.kind, cf.currency, cf.amount::float8 AS amount,
       cf.amount_usd::float8 AS "amountUsd", cf.amount_usd::float8 AS usd, cf.revision, ${who} AS investor
     FROM cashflows cf JOIN investors i ON i.ref = cf.investor_ref WHERE cf.fund_id = $1 ORDER BY cf.on_date, cf.txn_id`,
    [fund],
  )).rows;
}

/** Runs one GraphQL query for one client and records which fields it used. */
export async function query(client: string, source: string): Promise<ExecutionResult> {
  if (source.length > 2000) return { errors: [{ message: "Query is longer than 2000 characters" } as never] };
  let doc;
  try {
    doc = parse(source);
  } catch (e) {
    return { errors: [e as never] };
  }
  const errors = validate(schema, doc, specifiedRules);
  if (errors.length) return { errors };
  const used = new Map<string, boolean>();
  const info = new TypeInfo(schema);
  visit(doc, visitWithTypeInfo(info, {
    Field() {
      const parent = info.getParentType();
      const def = info.getFieldDef();
      if (parent && def && !parent.name.startsWith("__")) used.set(`${parent.name}.${def.name}`, def.deprecationReason != null);
    },
  }));
  const ctx: Ctx = { client, role: "analyst" };
  return scoped(ctx, async (c) => {
    const result = await execute({ schema, document: doc, rootValue: { funds: () => funds(c, ctx) } });
    for (const [field, deprecated] of used) {
      await c.query(
        `INSERT INTO field_usage VALUES ($1,$2,$3,1) ON CONFLICT (client_id, field) DO UPDATE SET calls = field_usage.calls + 1`,
        [client, field, deprecated],
      );
    }
    await audit(c, ctx, "GraphQL query", used.size);
    return result;
  });
}
