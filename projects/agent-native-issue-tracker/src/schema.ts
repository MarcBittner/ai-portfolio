import { buildSchema, graphql } from "graphql";
import { decide, execute, startRun, Step, STEPS } from "./agent";
import { LABELS, MEMBERS, PRIORITY_NAME, SAMPLES, TEAMS } from "./data";
import { PRODUCTION, report } from "./eval";
import { intake, validateDraft } from "./intake";
import { Ask } from "./llm";
import { Tracker } from "./store";

export const SDL = `
scalar JSON
type Team { code: String!, name: String!, lead: String! }
type Member { id: String!, name: String!, kind: String!, teams: [String!]! }
type Comment { by: String!, body: String! }
type Issue { id: ID!, title: String!, team: String!, priority: Int!, priorityName: String!, labels: [String!]!, assignee: String, status: String!, comments: [Comment!]! }
type Workspace { teams: [Team!]!, members: [Member!]!, labels: [String!]!, samples: JSON!, modelConfigured: Boolean! }
type Query {
  workspace: Workspace!
  issues: [Issue!]!
  runs: [JSON!]!
  audit: [String!]!
  evaluation: JSON!
}
input DraftInput { title: String!, text: String, team: String!, priority: Int!, labels: [String!] }
type Mutation {
  intake(text: String!, useModel: Boolean): JSON!
  createIssue(draft: DraftInput!): Issue!
  delegate(issueId: ID!, crashAfter: String, hijack: Boolean, useModel: Boolean): JSON!
  resume(runId: ID!, useModel: Boolean): JSON!
  decide(runId: ID!, approve: Boolean!): JSON!
}`;

const schema = buildSchema(SDL);
const present = (i: import("./types").Issue) => ({ ...i, priorityName: PRIORITY_NAME[i.priority] });

export function roots(tracker: Tracker, askFor: () => Ask | undefined) {
  const run = (id: string) => {
    const r = tracker.runs.get(id);
    if (!r) throw new Error(`no run ${id}`);
    return r;
  };
  const crash = (s: unknown): Step | undefined => {
    if (s == null || s === "") return undefined;
    if (!STEPS.includes(s as Step)) throw new Error(`crashAfter must be one of ${STEPS.join(", ")}`);
    return s as Step;
  };
  return {
    workspace: () => ({ teams: TEAMS, members: MEMBERS, labels: LABELS, samples: SAMPLES, modelConfigured: Boolean(process.env.LLM_GATEWAY_URL) }),
    issues: () => [...tracker.issues.values()].map(present),
    runs: () => [...tracker.runs.values()],
    audit: () => tracker.audit,
    evaluation: () => ({ ...report(), production: PRODUCTION }),
    intake: ({ text, useModel }: { text: string; useModel?: boolean }) => intake(text, tracker, useModel ? askFor() : undefined),
    createIssue: ({ draft }: { draft: Record<string, unknown> }) => {
      const v = validateDraft(draft);
      if (!v.ok) throw new Error(v.error);
      return present(tracker.create(v.value));
    },
    delegate: ({ issueId, crashAfter, hijack, useModel }: { issueId: string; crashAfter?: string; hijack?: boolean; useModel?: boolean }) => {
      if (!tracker.issues.has(issueId)) throw new Error(`no issue ${issueId}`);
      return execute(tracker, startRun(tracker, issueId), useModel ? askFor() : undefined, { crashAfter: crash(crashAfter), hijack });
    },
    resume: ({ runId, useModel }: { runId: string; useModel?: boolean }) => {
      const r = run(runId);
      if (r.status !== "interrupted") throw new Error(`run is ${r.status}, nothing to resume`);
      return execute(tracker, r, useModel ? askFor() : undefined);
    },
    decide: ({ runId, approve }: { runId: string; approve: boolean }) => decide(tracker, run(runId), approve),
  };
}

export async function runGraphql(tracker: Tracker, askFor: () => Ask | undefined, query: string, variables?: Record<string, unknown>) {
  return graphql({ schema, source: query, rootValue: roots(tracker, askFor), variableValues: variables });
}
