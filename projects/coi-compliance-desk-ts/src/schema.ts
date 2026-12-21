import { GraphQLSchema, buildSchema, execute as gqlExecute, parse, specifiedRules, validate } from "graphql";
import type { Ctx, Row } from "./service.ts";
import { TENANTS } from "./data.ts";
import type { Status } from "./types.ts";

const typeDefs = /* GraphQL */ `
  enum Status { compliant expiring expired non_compliant }
  type Requirement { coverage: String! minLimit: Float! additionalInsured: Boolean! }
  type Tenant { id: ID! name: String! kind: String! expiringWithinDays: Int! requirements: [Requirement!]! }
  type Certificate {
    id: ID!
    vendor: String!
    coverage: String!
    limit: Float!
    additionalInsured: Boolean!
    expiresOn: String!
    status: Status!
    reasons: [String!]!
    renewalRequestedOn: String
    vendorCertificates: [Certificate!]!
  }
  type Page { total: Int! rows: [Certificate!]! }
  type Counts { compliant: Int! expiring: Int! expired: Int! non_compliant: Int! }
  type Summary { total: Int! counts: Counts! renewalsRequested: Int! }
  type AuditEvent { id: ID! at: String! actor: String! action: String! certificateId: String! detail: String! prev: String! hash: String! }
  type AuditCheck { events: Int! intact: Boolean! }
  type BenchQuery { label: String! index: String docsExamined: Int! docsReturned: Int! ms: Float! }
  type Calls { calls: Int! ms: Float! }
  type Benchmark { queries: [BenchQuery!]! nPlusOne: Calls! batched: Calls! vendors: Int! documents: Int! store: String! }
  type BulkResult { requested: Int! skipped: Int! }
  type Query {
    tenants: [Tenant!]!
    summary(tenant: ID!): Summary!
    certificate(tenant: ID!, id: ID!): Certificate
    certificates(tenant: ID!, status: Status, first: Int = 25, after: Int = 0): Page!
    audit(tenant: ID!, certificateId: ID, first: Int = 20): [AuditEvent!]!
    verifyAudit(tenant: ID!): AuditCheck!
    benchmark(tenant: ID!): Benchmark!
  }
  type Mutation {
    requestRenewal(tenant: ID!, certificateId: ID!, actor: String = "demo user"): Certificate!
    requestRenewals(tenant: ID!, status: Status!, actor: String = "demo user"): BulkResult!
  }
`;

type Args = Record<string, unknown>;
const cert = (r: Row) => r;

const root = {
  tenants: () => TENANTS,
  summary: ({ tenant }: Args, c: Ctx) => c.svc.summary(tenant as string),
  certificate: ({ tenant, id }: Args, c: Ctx) => c.svc.certificate(tenant as string, id as string),
  certificates: async ({ tenant, status, first, after }: Args, c: Ctx) =>
    c.svc.page(tenant as string, (status as Status | undefined) ?? null, first as number, after as number),
  audit: async ({ tenant, certificateId, first }: Args, c: Ctx) =>
    (await c.svc.auditTrail(tenant as string, (certificateId as string | undefined) ?? null, first as number)).map((e) => ({ ...e, id: e._id })),
  verifyAudit: ({ tenant }: Args, c: Ctx) => c.svc.verifyAudit(tenant as string),
  benchmark: ({ tenant }: Args, c: Ctx) => c.svc.benchmark(tenant as string),
  requestRenewal: async ({ tenant, certificateId, actor }: Args, c: Ctx) => cert(await c.svc.requestRenewal(tenant as string, certificateId as string, actor as string)),
  requestRenewals: ({ tenant, status, actor }: Args, c: Ctx) => c.svc.requestRenewals(tenant as string, status as Status, actor as string),
};

const schema: GraphQLSchema = buildSchema(typeDefs);

const MAX_DEPTH = 4;

function depthOf(node: { selectionSet?: { selections: readonly unknown[] } }, d = 0): number {
  if (!node.selectionSet) return d;
  return Math.max(d, ...node.selectionSet.selections.map((s) => depthOf(s as typeof node, d + 1)));
}

const fieldResolver = async (source: any, args: Args, ctx: Ctx, info: { fieldName: string }) => {
  if (source === root || source === undefined) {
    const f = (root as Record<string, unknown>)[info.fieldName];
    return typeof f === "function" ? f(args, ctx) : f;
  }
  if (info.fieldName === "id") return source.id ?? source._id;
  if (info.fieldName === "vendorCertificates") return (await ctx.loader.load(source.tenantId, source.vendor)).map((c) => ctx.svc.row(c, ctx.svc.tenant(c.tenantId)));
  return typeof source[info.fieldName] === "function" ? source[info.fieldName](args, ctx) : source[info.fieldName];
};

export async function execute(query: string, variables: Record<string, unknown> | undefined, ctx: Ctx) {
  let doc;
  try {
    doc = parse(query);
  } catch (e) {
    return { errors: [{ message: (e as Error).message }] };
  }
  const errors = validate(schema, doc, specifiedRules);
  if (errors.length) return { errors: errors.map((e) => ({ message: e.message })) };
  for (const def of doc.definitions) if (def.kind === "OperationDefinition" && depthOf(def) > MAX_DEPTH + 2) return { errors: [{ message: "query is nested too deeply" }] };
  const out = await gqlExecute({ schema, document: doc, rootValue: root, contextValue: ctx, variableValues: variables, fieldResolver });
  return { data: out.data, errors: out.errors?.map((e) => ({ message: e.message })) };
}
