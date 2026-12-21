import { buildSchema } from "graphql";
import { applySync, assets, concepts, syncPlan, startUpload, uploadStatus } from "./creative.ts";
import { accept, suggest } from "./copy.ts";
import { APPS, CLIENTS } from "./data.ts";
import { connectors, monitor, runs, runNow } from "./integrations.ts";
import { projection, report, scopeFor, ScopeError, type GroupBy, type Scope, type View } from "./reports.ts";
import { createShare, getShare } from "./share.ts";

export { ScopeError };
export type Context = { visitor: string; clientId: string };

export const schema = buildSchema(`
  enum GroupBy { CHANNEL APP CREATIVE DAY }
  input ViewInput { groupBy: GroupBy!, appId: ID, channel: String, days: Int! }
  type App { id: ID!, name: String!, store: String! }
  type Client { id: ID!, name: String!, apps: [App!]! }
  type Line { key: String!, label: String!, spend: Int!, installs: Int!, cpi: Float!, ctr: Float!, trials: Int!, subs: Int!, revenue: Int, roas: Float }
  type DayPoint { date: String!, spend: Int! }
  type Forecast { date: String!, spend: Int!, low: Int!, high: Int! }
  type Projection { history: [DayPoint!]!, forecast: [Forecast!]!, monthEndTotal: Int!, monthToDate: Int!, slopePerDay: Float! }
  type SharedReport { view: String!, lines: [Line!]!, clientName: String!, readOnly: Boolean! }
  type Asset { id: ID!, conceptId: ID!, name: String!, kind: String!, sizeMB: Int!, tags: [String!]!, copy: [String!]!, origin: String! }
  type Concept { id: ID!, name: String!, angle: String!, app: App!, assets: [Asset!]! }
  type SyncPlan { added: [String!]!, changed: [String!]!, missing: [String!]! }
  type Upload { id: ID!, name: String!, size: Float!, received: Float!, chunkSize: Int!, done: Boolean!, sha256: String, assetId: ID }
  type CopyLine { text: String!, ok: Boolean!, why: String! }
  type Suggestion { tags: [String!]!, copy: [CopyLine!]!, source: String!, note: String! }
  type Run { id: ID!, connectorId: ID!, startedAt: String!, status: String!, attempts: Int!, backoffMs: [Int!]!, rowsPulled: Int!, expectedRows: Int!, durationMs: Int!, error: String }
  type Connector { id: ID!, name: String!, kind: String!, pulls: String!, state: String!, successRate: Int!, lastSuccessAt: String, alert: String, runs(last: Int): [Run!]! }
  type Query {
    clients: [Client!]!
    report(view: ViewInput!): [Line!]!
    projection(appId: ID): Projection!
    sharedReport(token: String!): SharedReport
    concepts: [Concept!]!
    syncPlan(conceptId: ID!): SyncPlan!
    upload(id: ID!): Upload!
    connectors: [Connector!]!
  }
  type Mutation {
    share(view: ViewInput!, hideRevenue: Boolean!): String!
    startUpload(conceptId: ID!, name: String!, size: Float!): Upload!
    syncFolder(conceptId: ID!): SyncPlan!
    suggest(assetId: ID!): Suggestion!
    accept(assetId: ID!, tags: [String!]!, lines: [String!]!): Asset!
    runConnector(id: ID!): Run!
  }
`);

const toView = (v: { groupBy: GroupBy; appId?: string; channel?: string; days: number }): View => v;
const scope = (ctx: Context): Scope => scopeFor(ctx.clientId);
const appOf = (id: string) => APPS.find((a) => a.id === id)!;
const myConcepts = (ctx: Context) => concepts.filter((c) => appOf(c.appId).clientId === ctx.clientId);
const mine = (ctx: Context, conceptId: string) => {
  if (!myConcepts(ctx).some((c) => c.id === conceptId)) throw new ScopeError(`concept "${conceptId}" is not in this client's scope`);
};

export const root = {
  clients: () => CLIENTS,
  report: ({ view }: { view: any }, ctx: Context) => report(scope(ctx), toView(view)),
  projection: ({ appId }: { appId?: string }, ctx: Context) => projection(scope(ctx), appId),
  sharedReport: ({ token }: { token: string }) => {
    const s = getShare(token);
    if (!s) return null;
    const client = CLIENTS.find((c) => c.id === s.scope.clientId)!;
    return { view: `${s.view.groupBy.toLowerCase()} · last ${s.view.days} days${s.view.appId ? ` · ${appOf(s.view.appId).name}` : ""}`, lines: report(s.scope, s.view), clientName: client.name, readOnly: true };
  },
  concepts: (_: unknown, ctx: Context) =>
    myConcepts(ctx).map((c) => ({ ...c, app: appOf(c.appId), assets: assets.filter((a) => a.conceptId === c.id) })),
  syncPlan: ({ conceptId }: { conceptId: string }, ctx: Context) => (mine(ctx, conceptId), syncPlan(conceptId)),
  upload: ({ id }: { id: string }) => uploadStatus(id),
  connectors: () =>
    monitor().map((m) => ({ ...m, runs: ({ last }: { last?: number }) => runs.filter((r) => r.connectorId === m.id).slice(-(last ?? 14)).reverse() })),
  share: ({ view, hideRevenue }: { view: any; hideRevenue: boolean }, ctx: Context) => {
    const v = toView(view);
    report(scope(ctx), v);
    return createShare(scope(ctx), v, hideRevenue);
  },
  startUpload: ({ conceptId, name, size }: { conceptId: string; name: string; size: number }, ctx: Context) => (mine(ctx, conceptId), startUpload(conceptId, name, size)),
  syncFolder: ({ conceptId }: { conceptId: string }, ctx: Context) => (mine(ctx, conceptId), applySync(conceptId)),
  suggest: ({ assetId }: { assetId: string }, ctx: Context) => suggest(assetId, ctx.visitor),
  accept: ({ assetId, tags, lines }: { assetId: string; tags: string[]; lines: string[] }) => accept(assetId, tags, lines),
  runConnector: ({ id }: { id: string }) => runNow(id),
};
export { connectors };
