import { buildSchema, graphql } from "graphql";
import { COVERAGES } from "./data.ts";
import type { Certificate, Coverage, Tenant, Vendor } from "./data.ts";
import { daysBetween, evaluate, SEVERITY } from "./rules.ts";
import type { Status } from "./rules.ts";
import type { Collection } from "./store.ts";

export type Strategy = "naive" | "batched" | "indexed";
export const STRATEGIES: Strategy[] = ["naive", "batched", "indexed"];

export interface World {
  today: string;
  tenants: Collection<Tenant>;
  vendors: Collection<Vendor>;
  certificates: Collection<Certificate>;
  renewals: { id: string; vendorId: string; coverage: string; at: string }[];
}

export const typeDefs = `
type Query {
  tenants: [Tenant!]!
  summary(tenantId: ID!): Summary!
  vendors(tenantId: ID!, status: String, first: Int = 20, after: Int = 0): VendorPage!
  vendor(id: ID!): Vendor
}
type Mutation { requestRenewal(vendorId: ID!, coverage: String!): Renewal! }
type Tenant { id: ID!, name: String!, requirements: [Requirement!]! }
type Requirement { coverage: String!, minLimit: Float! }
type Vendor { id: ID!, name: String!, trade: String!, status: String!, findings: [Finding!]!, certificates(coverage: String): [Certificate!]! }
type Certificate { id: ID!, coverage: String!, limit: Float!, issuedOn: String!, expiresOn: String!, insurer: String!, daysToExpiry: Int! }
type Finding { coverage: String!, status: String!, detail: String! }
type VendorPage { total: Int!, items: [Vendor!]! }
type StatusCount { status: String!, count: Int! }
type WeekBucket { weekStarting: String!, expiring: Int! }
type Summary { total: Int!, counts: [StatusCount!]!, expiringByWeek: [WeekBucket!]! }
type Renewal { id: ID!, vendorId: ID!, coverage: String!, message: String! }
`;

const schema = buildSchema(typeDefs);

export class Ctx {
  private pending: { vendorId: string; resolve: (c: Certificate[]) => void }[] = [];
  readonly world: World;
  readonly strategy: Strategy;
  constructor(world: World, strategy: Strategy) {
    this.world = world;
    this.strategy = strategy;
  }

  certificatesOf(vendorId: string): Promise<Certificate[]> {
    const certs = this.world.certificates;
    if (this.strategy === "naive") return Promise.resolve(certs.find({ vendorId }));
    if (this.strategy === "indexed") return Promise.resolve(certs.findByIndex("vendorId", vendorId));
    return new Promise((resolve) => {
      if (this.pending.length === 0) queueMicrotask(() => this.flush());
      this.pending.push({ vendorId, resolve });
    });
  }

  private flush() {
    const batch = this.pending;
    this.pending = [];
    const ids = [...new Set(batch.map((b) => b.vendorId))];
    const byVendor = new Map<string, Certificate[]>();
    for (const c of this.world.certificates.find({ vendorId: { $in: ids } })) {
      const list = byVendor.get(c.vendorId);
      if (list) list.push(c);
      else byVendor.set(c.vendorId, [c]);
    }
    for (const b of batch) b.resolve(byVendor.get(b.vendorId) ?? []);
  }
}

function certView(c: Certificate, today: string) {
  return { id: c._id, coverage: c.coverage, limit: c.limit, issuedOn: c.issuedOn, expiresOn: c.expiresOn, insurer: c.insurer, daysToExpiry: daysBetween(today, c.expiresOn) };
}

function vendorView(v: Vendor, ctx: Ctx) {
  const tenant = ctx.world.tenants.docs.find((t) => t._id === v.tenantId)!;
  const evaluated = async () => evaluate(tenant, await ctx.certificatesOf(v._id), ctx.world.today);
  return {
    id: v._id, name: v.name, trade: v.trade,
    status: async () => (await evaluated()).status,
    findings: async () => (await evaluated()).findings,
    certificates: async ({ coverage }: { coverage?: string }) => {
      const all = await ctx.certificatesOf(v._id);
      return all.filter((c) => !coverage || c.coverage === coverage).sort((a, b) => (a.expiresOn < b.expiresOn ? 1 : -1)).map((c) => certView(c, ctx.world.today));
    },
  };
}

function weekStart(isoDate: string): string {
  const d = new Date(isoDate + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}

export function summaryPipeline(tenantId: string, today: string, horizonDays = 56) {
  const end = new Date(Date.parse(today) + horizonDays * 86_400_000).toISOString().slice(0, 10);
  return [
    { $match: { tenantId } },
    { $sort: { expiresOn: -1 } },
    { $group: { _id: { vendorId: "$vendorId", coverage: "$coverage" }, expiresOn: { $first: "$expiresOn" } } },
    { $match: { expiresOn: { $gte: today, $lt: end } } },
  ];
}

const root = (ctx: Ctx) => ({
  tenants: () => ctx.world.tenants.docs.map((t) => ({ id: t._id, name: t.name, requirements: t.requirements })),
  vendor: ({ id }: { id: string }) => {
    const v = ctx.world.vendors.docs.find((x) => x._id === id);
    return v ? vendorView(v, ctx) : null;
  },
  vendors: async ({ tenantId, status, first, after }: { tenantId: string; status?: string; first: number; after: number }) => {
    const all = ctx.world.vendors.docs.filter((v) => v.tenantId === tenantId).map((v) => vendorView(v, ctx));
    const matched = status ? (await Promise.all(all.map(async (v) => ((await v.status()) === status ? v : null)))).filter((v) => v !== null) : all;
    const size = Math.min(Math.max(first, 1), 50);
    return { total: matched.length, items: matched.slice(Math.max(after, 0), Math.max(after, 0) + size) };
  },
  summary: async ({ tenantId }: { tenantId: string }) => {
    const views = ctx.world.vendors.docs.filter((v) => v.tenantId === tenantId).map((v) => vendorView(v, ctx));
    const statuses = (await Promise.all(views.map((v) => v.status()))) as Status[];
    const counts = new Map<Status, number>();
    for (const s of statuses) counts.set(s, (counts.get(s) ?? 0) + 1);
    const buckets = new Map<string, number>();
    for (const row of ctx.world.certificates.aggregate(summaryPipeline(tenantId, ctx.world.today))) {
      const w = weekStart(String(row.expiresOn));
      buckets.set(w, (buckets.get(w) ?? 0) + 1);
    }
    return {
      total: views.length,
      counts: [...counts].sort((a, b) => SEVERITY[b[0]] - SEVERITY[a[0]]).map(([status, count]) => ({ status, count })),
      expiringByWeek: [...buckets].sort().map(([weekStarting, expiring]) => ({ weekStarting, expiring })),
    };
  },
  requestRenewal: ({ vendorId, coverage }: { vendorId: string; coverage: string }) => {
    const v = ctx.world.vendors.docs.find((x) => x._id === vendorId);
    if (!v) throw new Error("Unknown vendor");
    if (!(COVERAGES as readonly string[]).includes(coverage)) throw new Error("Unknown coverage");
    const id = `r${ctx.world.renewals.length + 1}`;
    ctx.world.renewals.push({ id, vendorId, coverage: coverage as Coverage, at: ctx.world.today });
    if (ctx.world.renewals.length > 200) ctx.world.renewals.shift();
    return { id, vendorId, coverage, message: `Renewal request for ${coverage} recorded for ${v.name}. Nothing is sent: this is a demo.` };
  },
});

export async function execute(world: World, strategy: Strategy, query: string, variables?: Record<string, unknown>) {
  const ctx = new Ctx(world, strategy);
  return graphql({ schema, source: query, rootValue: root(ctx), variableValues: variables });
}
