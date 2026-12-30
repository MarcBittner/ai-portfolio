import { ApolloServer } from "@apollo/server";
import { GraphQLError, Kind, type ValidationRule } from "graphql";
import { node } from "./bpmn.js";
import type { App, Desk, Role } from "./desk.js";
import type { Change } from "./release.js";

export interface Ctx { desk: Desk; role: Role }

const typeDefs = `#graphql
  enum ChangeKind { AUTOMATE_INCOME SECOND_APPROVAL_LIMIT ADD_FRAUD_SCREEN }
  input ChangeInput { kind: ChangeKind!, limit: Int }
  type Application {
    id: ID! amount: Int! purpose: String! step: String! stepName: String! owner: String
    "applicant, officer, underwriter" borrower: String
    "applicant, officer, underwriter" income: Int
    "officer, underwriter" creditScore: Int
    "officer" taxIdLast4: String
    "underwriter" underwriterNotes: String
  }
  type Step { id: ID! name: String! kind: String! owner: String }
  type Row { id: ID! effect: String! waitingAt: String! detail: String! }
  type TaskRef { id: ID! name: String! }
  type Preview { version: Int! verdict: String! canRelease: Boolean! rows: [Row!]! newTasks: [TaskRef!]! }
  type Query {
    applications: [Application!]!
    process: [Step!]!
    version: Int!
    audit: [String!]!
    preview(change: ChangeInput!, mapTo: ID): Preview!
  }
  type Mutation {
    act(id: ID!, approve: Boolean!): Application!
    release(change: ChangeInput!, mapTo: ID): Int!
  }
`;

const only = (...roles: Role[]) => (key: keyof App) => (a: App, _: unknown, c: Ctx) => {
  if (!roles.includes(c.role)) throw new GraphQLError(`hidden from the ${c.role}`, { extensions: { code: "FORBIDDEN" } });
  return a[key];
};
const domain = <T>(f: () => T): T => {
  try { return f(); } catch (e) { throw new GraphQLError((e as Error).message, { extensions: { code: "REFUSED" } }); }
};

const resolvers = {
  Application: {
    borrower: only("applicant", "officer", "underwriter")("borrower"),
    income: only("applicant", "officer", "underwriter")("income"),
    creditScore: only("officer", "underwriter")("creditScore"),
    taxIdLast4: only("officer")("taxIdLast4"),
    underwriterNotes: only("underwriter")("notes"),
    step: (a: App) => a.at,
    stepName: (a: App, _: unknown, c: Ctx) => node(c.desk.process, a.at)?.name ?? a.at,
    owner: (a: App, _: unknown, c: Ctx) => node(c.desk.process, a.at)?.group ?? null,
  },
  Query: {
    applications: (_: unknown, __: unknown, c: Ctx) => c.desk.visible(c.role),
    process: (_: unknown, __: unknown, c: Ctx) => c.desk.process.nodes.filter((n) => n.kind === "userTask" || n.kind === "serviceTask").map((n) => ({ ...n, owner: n.group })),
    version: (_: unknown, __: unknown, c: Ctx) => c.desk.process.version,
    audit: (_: unknown, __: unknown, c: Ctx) => (c.role === "applicant" ? [] : c.desk.log.slice(-8).reverse()),
    preview: (_: unknown, a: { change: Change; mapTo?: string }, c: Ctx) => domain(() => {
      if (c.role !== "engineer") throw new Error(`release checks are for the engineer, not the ${c.role}`);
      return c.desk.preview(a.change, a.mapTo);
    }),
  },
  Mutation: {
    act: (_: unknown, a: { id: string; approve: boolean }, c: Ctx) => domain(() => c.desk.act(c.role, a.id, a.approve)),
    release: (_: unknown, a: { change: Change; mapTo?: string }, c: Ctx) => domain(() => c.desk.release(c.role, a.change, a.mapTo)),
  },
};

// Visitors type their own queries: cap the work one request can ask for.
const small: ValidationRule = (ctx) => {
  let fields = 0;
  return {
    Field() { if (++fields === 61) ctx.reportError(new GraphQLError("query too large: 60 fields at most")); },
    FragmentSpread(n) { ctx.reportError(new GraphQLError("fragments are off in this demo", { nodes: n })); },
    OperationDefinition() {
      if (ctx.getDocument().definitions.filter((d) => d.kind === Kind.OPERATION_DEFINITION).length > 1) ctx.reportError(new GraphQLError("one operation per request"));
    },
  };
};

export async function graphqlServer() {
  const server = new ApolloServer<Ctx>({ typeDefs, resolvers, validationRules: [small], introspection: true, includeStacktraceInErrorResponses: false, parseOptions: { maxTokens: 600 } });
  await server.start();
  return server;
}
