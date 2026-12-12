import { buildSchema, GraphQLError, graphql } from "graphql";
import { INVOICE, LINES, NOTICES, TARIFF } from "./data.ts";
import { diffDays } from "./dates.ts";
import { Desk, DeskError } from "./desk.ts";
import { evaluate } from "./evaluate.ts";

export const SDL = `
type Query {
  state: State!
  log: AuditLog!
  evaluation: EvalReport!
}

type Mutation {
  runAudit: Audit!
  readNotice(text: String!): NoticeReading!
  applyException(approver: String!): Applied!
  draftDispute: Letter!
  sendDispute(approver: String!): Sent!
}

type State {
  invoice: Invoice!
  tariff: [TariffRow!]!
  notices: [Notice!]!
  lines: [InvoiceLine!]!
}
type Invoice { number: String!, carrier: String!, issued: String! }
type TariffRow { charge: String!, rate: Int!, freeDays: Int!, freeCounts: String! }
type Notice { key: String!, text: String! }
type InvoiceLine { line: String!, container: String!, charge: String!, from: String!, to: String!, rate: Int!, billed: Int! }

type Audit { lines: [LineResult!]!, totals: Totals!, feeds: FeedHealth! }
type Totals { billed: Int!, dispute: Int!, review: Int!, linesOk: Int!, linesDispute: Int!, linesReview: Int! }
type LineResult {
  line: String!, container: String!, charge: String!, from: String!, to: String!, rate: Int!
  billed: Int!, allowed: Int!, overcharge: Int!, atStake: Int!, verdict: String!
  range: [Int!], calendar: [CalendarDay!]!, findings: [Finding!]!
}
type CalendarDay { date: String!, status: String!, billed: Int!, allowed: Int! }
type Finding { rule: String!, text: String!, amount: Int! }
type FeedHealth {
  terminalRows: Int!, carrierRows: Int!, repeatsDropped: Int!, confirmedByBoth: Int!
  unmapped: [Unmapped!]!, conflicts: [Conflict!]!
}
type Unmapped { source: String!, container: String!, code: String! }
type Conflict { container: String!, event: String!, dates: [String!]! }

type NoticeReading { proposal: Proposal, source: String!, tier: String!, label: String!, check: String! }
type Proposal { type: String!, from: String!, to: String! }
type Applied { before: Int!, after: Int!, audit: Audit! }
type Letter { text: String!, tier: String!, label: String!, checksPassed: Boolean!, check: String! }
type Sent { sent: Boolean!, simulated: Boolean!, heldForReview: [String!]! }
type AuditLog { entries: [LogEntry!]!, chainOk: Boolean! }
type LogEntry { n: Int!, who: String!, action: String!, detail: String!, hash: String! }
type EvalReport { cases: Int!, perRule: [RuleScore!]!, notices: String!, inventedAmountRefused: Boolean!, failures: [String!]!, passed: Boolean! }
type RuleScore { rule: String!, expected: Int!, found: Int!, correct: Int! }
`;

export const schema = buildSchema(SDL);

export interface Ctx {
  desk: Desk;
  visitor: string;
}

const guard = async <T>(fn: () => Promise<T>): Promise<T> => {
  try {
    return await fn();
  } catch (e) {
    if (e instanceof DeskError) throw new GraphQLError(e.reason, { extensions: { status: e.status } });
    throw e;
  }
};

const root = {
  state: () => ({
    invoice: INVOICE,
    tariff: Object.entries(TARIFF).map(([charge, t]) => ({ charge, rate: t.rate, freeDays: t.freeDays, freeCounts: t.freeCounts })),
    notices: Object.entries(NOTICES).map(([key, text]) => ({ key, text })),
    lines: LINES.map((l) => ({ ...l, billed: l.rate * (diffDays(l.to, l.from) + 1) })),
  }),
  log: async (_a: unknown, ctx: Ctx) => ({ entries: await ctx.desk.entries(), chainOk: await ctx.desk.verifyChain() }),
  evaluation: () => evaluate(),
  runAudit: (_: unknown, ctx: Ctx) => ctx.desk.audited(),
  readNotice: (a: { text: string }, ctx: Ctx) => ctx.desk.read(a.text.slice(0, 500), ctx.visitor),
  applyException: (a: { approver: string }, ctx: Ctx) => guard(() => ctx.desk.apply(a.approver)),
  draftDispute: (_: unknown, ctx: Ctx) => ctx.desk.draft(ctx.visitor),
  sendDispute: (a: { approver: string }, ctx: Ctx) => guard(() => ctx.desk.send(a.approver)),
};

export async function execute(source: string, variables: Record<string, unknown> | undefined, ctx: Ctx) {
  return graphql({ schema, source, variableValues: variables, rootValue: root, contextValue: ctx });
}
