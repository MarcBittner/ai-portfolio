import { Agent } from "@mastra/core/agent";
import { Mastra } from "@mastra/core/mastra";
import { InMemoryStore } from "@mastra/core/storage";
import { createTool } from "@mastra/core/tools";
import { createStep, createWorkflow } from "@mastra/core/workflows";
import { z } from "zod";
import { report, type Report } from "./data.js";
import { canary, decide, inventedNumbers, type Decision } from "./decide.js";
import { gatewayModel, type Gateway, type ModelNote } from "./model.js";

const must = (id: string): Report => {
  const r = report(id);
  if (!r) throw new Error(`unknown report ${id}`);
  return r;
};
const byId = z.object({ reportId: z.string() });

export const tools = {
  readMetrics: createTool({
    id: "read-metrics",
    description: "Current and baseline metrics for the affected service",
    inputSchema: byId,
    execute: async ({ reportId }) => ({ metrics: must(reportId).metrics }),
  }),
  searchLogs: createTool({
    id: "search-logs",
    description: "Recent log lines for the affected service",
    inputSchema: byId,
    execute: async ({ reportId }) => ({ logs: must(reportId).logs }),
  }),
  listDeploys: createTool({
    id: "list-deploys",
    description: "Recent releases of the affected service",
    inputSchema: byId,
    execute: async ({ reportId }) => ({ deploys: must(reportId).deploys }),
  }),
};

const decisionSchema = z.custom<Decision>();
const draftSchema = z.object({
  reportId: z.string(),
  decision: decisionSchema,
  reply: z.string(),
  replySource: z.enum(["model", "code"]),
  replyNote: z.string(),
  taskBrief: z.string(),
});

export function templateReply(r: Report, d: Decision): string {
  if (d.action === "ask-customer")
    return "Thanks for flagging this. I can't see a fault yet. Which page is slow, around what time, and how long does it take to load?";
  const doing = {
    rollback: `We are rolling back release ${d.suspectDeploy}`,
    "fix-forward": "We are applying a forward fix",
    "config-change": "We are changing a setting on your environment",
  }[d.action];
  return `Thanks, you're right: we can see the problem in ${r.service}. ${doing}, starting with a small share of traffic. I'll confirm here once it is verified.`;
}

function taskBrief(r: Report, d: Decision): string {
  return [
    `Goal: ${r.fix}`,
    `Service: ${r.service}`,
    `Evidence: ${d.why.join("; ")}`,
    `Done when: a failing test reproduces "${r.logs[0].replace(/\s+/g, " ")}", then passes.`,
    `Blast radius: canary 5% → 25% → 100%, revert automatically above 1% errors.`,
  ].join("\n");
}

export function buildTriage(gateway: Gateway) {
  const gather = createStep({
    id: "gather-evidence",
    inputSchema: byId,
    outputSchema: z.object({ reportId: z.string(), toolCalls: z.array(z.object({ tool: z.string(), result: z.any() })) }),
    execute: async ({ inputData }) => {
      const toolCalls = [];
      for (const t of Object.values(tools))
        toolCalls.push({ tool: t.id, result: await t.execute!(inputData, {} as never) });
      return { reportId: inputData.reportId, toolCalls };
    },
  });

  const judge = createStep({
    id: "decide-in-code",
    inputSchema: gather.outputSchema,
    outputSchema: z.object({ reportId: z.string(), decision: decisionSchema }),
    execute: async ({ inputData }) => ({ reportId: inputData.reportId, decision: decide(must(inputData.reportId)) }),
  });

  const draft = createStep({
    id: "draft-reply",
    inputSchema: judge.outputSchema,
    outputSchema: draftSchema,
    execute: async ({ inputData }) => {
      const r = must(inputData.reportId);
      const d = inputData.decision;
      let note: ModelNote = { tier: "none", label: "" };
      const agent = new Agent({
        id: "support-engineer",
        name: "Support engineer",
        instructions:
          "You are an engineer replying to a customer. Write at most 3 short plain sentences. Say what we see and what we are doing next. Do not promise a time. Do not use any number that is not in the facts.",
        model: gatewayModel(gateway, (n) => (note = n)) as never,
      });
      const facts = `Customer wrote: ${r.text}\nService: ${r.service}\nFindings: ${d.why.join("; ")}\nNext step: ${
        d.action === "ask-customer" ? "ask which page, what time, how slow" : r.fix
      }`;
      let reply = templateReply(r, d);
      let replySource: "model" | "code" = "code";
      let replyNote = "";
      try {
        const out = (await agent.generate(facts, { maxRetries: 0 } as never)).text.trim();
        const invented = inventedNumbers(out, facts);
        if (note.tier === "offline" || !out) replyNote = "No model was available, so code wrote this reply.";
        else if (d.action === "ask-customer" && !out.includes("?"))
          replyNote = "Model draft rejected: it did not ask the customer a question. Code wrote this reply.";
        else if (invented.length)
          replyNote = `Model draft rejected: it used numbers not in the evidence (${invented.join(", ")}). Code wrote this reply.`;
        else {
          reply = out;
          replySource = "model";
          replyNote = note.label || "Written by the model; every number checked against the evidence.";
        }
      } catch (e) {
        replyNote = `Model call failed (${(e as Error).message}). Code wrote this reply.`;
      }
      return { reportId: r.id, decision: d, reply, replySource, replyNote, taskBrief: taskBrief(r, d) };
    },
  });

  const approve = createStep({
    id: "human-approval",
    inputSchema: draftSchema,
    outputSchema: draftSchema.extend({ approved: z.boolean(), badFix: z.boolean() }),
    suspendSchema: z.object({ draft: draftSchema }),
    resumeSchema: z.object({ approved: z.boolean(), badFix: z.boolean().default(false) }),
    execute: async ({ inputData, resumeData, suspend }) => {
      if (!resumeData) return suspend({ draft: inputData });
      return { ...inputData, approved: resumeData.approved, badFix: resumeData.badFix ?? false };
    },
  });

  const ship = createStep({
    id: "canary-and-verify",
    inputSchema: approve.outputSchema,
    outputSchema: z.object({ outcome: z.string(), stages: z.array(z.any()), summary: z.string() }),
    execute: async ({ inputData }) => {
      const r = must(inputData.reportId);
      if (!inputData.approved) return { outcome: "held", stages: [], summary: "Held by the reviewer. Nothing changed." };
      if (inputData.decision.action === "ask-customer")
        return { outcome: "question-sent", stages: [], summary: "Question sent to the customer. No code changed." };
      const roll = canary(inputData.badFix ? 6.4 : r.canaryErrorRate);
      const last = roll.stages[roll.stages.length - 1];
      return {
        ...roll,
        summary:
          roll.outcome === "shipped"
            ? `Shipped. Errors held at ${last.errorRate}% through 100% of traffic. Added to Friday's demo list.`
            : `Reverted automatically: ${last.errorRate}% errors at ${last.trafficPct}% of traffic, over the 1% budget. ${100 - last.trafficPct}% of traffic never saw it.`,
      };
    },
  });

  const workflow = createWorkflow({ id: "issue-to-ship", inputSchema: byId, outputSchema: ship.outputSchema })
    .then(gather)
    .then(judge)
    .then(draft)
    .then(approve)
    .then(ship)
    .commit();

  const mastra = new Mastra({ workflows: { issueToShip: workflow }, storage: new InMemoryStore(), logger: false });
  return mastra.getWorkflow("issueToShip");
}
