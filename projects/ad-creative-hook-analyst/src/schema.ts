import { buildSchema } from "graphql";
import { generateAds } from "./data.ts";
import { runEval } from "./eval.ts";
import { checkText, explain } from "./explain.ts";
import { decide, playbookFor } from "./playbook.ts";
import { hookStats } from "./stats.ts";
import { tagByRules, tagLine } from "./tagger.ts";
import { HOOK_LABEL } from "./taxonomy.ts";

export const ads = generateAds();
const tags = new Map(ads.map((a) => [a.id, tagByRules(a.line)]));
export const stats = hookStats(ads, new Map([...tags].map(([id, t]) => [id, t.tag])));

export type Context = {
  visitor: string;
  session: string;
};

export const schema = buildSchema(`
  type Ad { id: ID!, platform: String!, line: String!, spend: Int!, revenue: Int!, hook: String!, evidence: String! }
  type HookStat { hook: String!, label: String!, ads: Int!, spend: Int!, hookRate: Float!, ctr: Float!, roas: Float!, low: Float!, high: Float!, verdict: String!, adIds: [ID!]! }
  type Play { id: ID!, rule: String!, why: String!, status: String! }
  type Explanation { text: String!, advice: String!, source: String!, rejected: String! }
  type Tagged { tag: String!, label: String!, evidence: String!, by: String!, note: String!, history: HookStat }
  type EvalRow { hook: String!, total: Int!, right: Int!, wrong: Int!, abstained: Int! }
  type Check { ok: Boolean!, reason: String! }
  type Query { ads: [Ad!]!, hooks: [HookStat!]!, playbook: [Play!]!, evaluation: [EvalRow!]! }
  type Mutation {
    explain: Explanation!
    tag(line: String!): Tagged!
    check(text: String!): Check!
    decide(id: ID!, approve: Boolean!): [Play!]!
  }
`);

function bounded(s: string, max: number) {
  if (!s.trim() || s.length > max) throw new Error(`text must be 1 to ${max} characters`);
  return s.trim();
}

export const root = {
  ads: () => ads.map((a) => ({ ...a, hook: HOOK_LABEL[tags.get(a.id)!.tag], evidence: tags.get(a.id)!.evidence })),
  hooks: () => stats,
  playbook: (_: unknown, ctx: Context) => playbookFor(ctx.session, stats),
  evaluation: () => runEval(),
  explain: (_: unknown, ctx: Context) =>
    explain(stats, playbookFor(ctx.session, stats).filter((p) => p.status === "approved").map((p) => p.rule), ctx.visitor),
  tag: async ({ line }: { line: string }, ctx: Context) => {
    const t = await tagLine(bounded(line, 200), ctx.visitor);
    return { ...t, label: HOOK_LABEL[t.tag], history: stats.find((s) => s.hook === t.tag && s.hook !== "unclear") ?? null };
  },
  check: ({ text }: { text: string }) => {
    const reason = checkText(bounded(text, 600), stats);
    return { ok: !reason, reason };
  },
  decide: ({ id, approve }: { id: string; approve: boolean }, ctx: Context) => decide(ctx.session, id, approve, stats),
};
