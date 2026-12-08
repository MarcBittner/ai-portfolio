import { randomUUID } from "node:crypto";
import express from "express";
import { buildSchema, GraphQLError } from "graphql";
import { createHandler } from "graphql-http/lib/use/express";
import type { Chat } from "./llm.ts";
import type { EvalReport, Model, Row } from "./ml.ts";
import { ask, draftCounter, type Draft } from "./negotiate.ts";
import { review, type Review } from "./review.ts";
import { SAMPLES } from "./samples.ts";
import type { Store } from "./store.ts";

const schema = buildSchema(`
  type Sample { id: ID!, title: String!, hint: String!, text: String!, question: String! }
  type Label { category: String!, confidence: Float! }
  type Clause { n: Int!, text: String!, injection: Boolean!, labels: [Label!]! }
  type Finding { id: ID!, category: String!, severity: String!, clause: Int, why: String!, position: String! }
  type Review { id: ID!, risk: String!, clauses: [Clause!]!, findings: [Finding!]! }
  type Precedent { id: ID!, text: String! }
  type Proposal { findingId: ID!, text: String!, source: String!, tier: String!, label: String!, checks: String!, precedents: [Precedent!]!, status: String! }
  type Answer { text: String!, abstained: Boolean!, tier: String!, label: String!, citations: [Int!]!, checks: String! }
  type Event { n: Int!, at: String!, action: String! }
  type Session { proposals: [Proposal!]!, audit: [Event!]! }
  type Send { sent: Boolean!, message: String! }
  type Scores { precision: Float!, recall: Float!, support: Int! }
  type EvalRow { category: String!, keyword: Scores!, bm25: Scores!, model: Scores! }
  type Macro { keyword: Scores!, bm25: Scores!, model: Scores! }
  type Eval { testContracts: Int!, testClauses: Int!, rows: [EvalRow!]!, macro: Macro! }
  type Query { samples: [Sample!]!, evaluation: Eval!, session(reviewId: ID!): Session!, store: String! }
  type Mutation {
    review(text: String!): Review!
    draft(reviewId: ID!, findingId: ID!): Proposal!
    decide(reviewId: ID!, findingId: ID!, approve: Boolean!): Session!
    send(reviewId: ID!): Send!
    ask(reviewId: ID!, question: String!): Answer!
  }
`);

interface Proposal extends Draft { findingId: string; status: "proposed" | "approved" | "rejected" }
interface SessionDoc { review: Review; proposals: Proposal[]; audit: { n: number; at: string; action: string }[] }

export interface Deps { model: Model; bank: Row[]; report: EvalReport; store: Store; chat: Chat }

export function createApp({ model, bank, report, store, chat }: Deps, publicDir?: string) {
  const load = async (id: string) => {
    const s = await store.get<SessionDoc>(id);
    if (!s) throw new Error("Review expired or unknown. Run the review again.");
    return s;
  };
  const log = (s: SessionDoc, action: string) => s.audit.push({ n: s.audit.length + 1, at: new Date().toISOString(), action });

  const root = {
    samples: () => SAMPLES,
    evaluation: () => report,
    store: () => store.kind,
    session: ({ reviewId }: { reviewId: string }) => load(reviewId),
    async review({ text }: { text: string }) {
      const id = randomUUID();
      const r = review(text, model);
      const s: SessionDoc = { review: r, proposals: [], audit: [] };
      log(s, `Reviewed ${r.clauses.length} clauses, ${r.findings.length} finding(s)`);
      await store.put(id, s);
      return { id, ...r };
    },
    async draft({ reviewId, findingId }: { reviewId: string; findingId: string }, ctx: { visitor: string }) {
      const finding = (await load(reviewId)).review.findings.find((f) => f.id === findingId);
      if (!finding) throw new Error("Unknown finding");
      const clause = (await load(reviewId)).review.clauses.find((c) => c.n === finding.clause);
      const proposal: Proposal = { ...(await draftCounter(finding, clause, bank, model, chat, ctx.visitor)), findingId, status: "proposed" };
      const s = await load(reviewId);
      s.proposals = [...s.proposals.filter((p) => p.findingId !== findingId), proposal];
      log(s, `Drafted counter-language for ${findingId} (${proposal.source}, tier ${proposal.tier})`);
      await store.put(reviewId, s);
      return proposal;
    },
    async decide({ reviewId, findingId, approve }: { reviewId: string; findingId: string; approve: boolean }) {
      const s = await load(reviewId);
      const p = s.proposals.find((x) => x.findingId === findingId);
      if (!p) throw new Error("Nothing drafted for that finding");
      p.status = approve ? "approved" : "rejected";
      log(s, `Person ${p.status} ${findingId}`);
      await store.put(reviewId, s);
      return s;
    },
    async send({ reviewId }: { reviewId: string }) {
      const s = await load(reviewId);
      const approved = s.proposals.filter((p) => p.status === "approved").length;
      const open = s.proposals.filter((p) => p.status === "proposed").length;
      const sent = approved > 0 && open === 0;
      const message = sent
        ? `Simulated: redline with ${approved} approved change(s) sent. Nothing leaves this demo.`
        : open
          ? `Blocked: ${open} draft(s) still need a person's decision.`
          : "Blocked: no approved change to send.";
      log(s, message);
      await store.put(reviewId, s);
      return { sent, message };
    },
    async ask({ reviewId, question }: { reviewId: string; question: string }, ctx: { visitor: string }) {
      return ask(question, (await load(reviewId)).review, chat, ctx.visitor);
    },
  };

  // graphql-js calls rootValue functions as (args, context)
  const app = express();
  app.disable("x-powered-by");
  app.get("/health", (_req, res) => void res.json({ ok: true, store: store.kind }));
  app.use("/graphql", express.json({ limit: "200kb" }), createHandler({
    schema,
    rootValue: root,
    context: (req) => ({ visitor: String(req.raw.headers["x-forwarded-for"] ?? req.raw.socket.remoteAddress ?? "").split(",")[0] }),
    validationRules: (_req, _args, rules) => [
      ...rules,
      // one model call per request, so aliases cannot multiply gateway quota
      (ctx) => ({
        OperationDefinition(node) {
          if (node.selectionSet.selections.length > 3 || node.selectionSet.selections.some((s) => s.kind !== "Field")) ctx.reportError(new GraphQLError("Too many root fields"));
        },
      }),
    ],
  }));
  if (publicDir) app.use(express.static(publicDir));
  return app;
}
