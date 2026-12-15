import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { runEvals } from "./evaluate.ts";
import { checkGuardrails } from "./guardrails.ts";
import type { Router } from "./router.ts";

const text = (v: unknown) => ({ content: [{ type: "text" as const, text: JSON.stringify(v, null, 2) }] });

export function buildMcpServer(router: Router): McpServer {
  const server = new McpServer({ name: "agent-platform-router", version: "1.0.0" });
  // the SDK's generic overloads exceed tsc's instantiation depth with zod shapes, so register through a plain signature
  const tool = server.tool.bind(server) as unknown as (
    name: string,
    description: string,
    shape: Record<string, z.ZodTypeAny>,
    cb: (args: any) => Promise<unknown>,
  ) => void;

  tool(
    "route_completion",
    "Route a prompt through guardrails, model ranking and fallback, then return the answer with cost and latency.",
    {
      prompt: z.string().min(1).max(4000),
      objective: z.enum(["cost", "quality", "latency"]).optional(),
      break_models: z.array(z.string()).optional(),
    },
    async ({ prompt, objective, break_models }: { prompt: string; objective?: "cost" | "quality" | "latency"; break_models?: string[] }) => {
      const r = await router.route({
        prompt,
        visitor: "mcp",
        ...(objective ? { objective } : {}),
        ...(break_models ? { breakModels: break_models } : {}),
      });
      return text(r);
    },
  );

  tool("list_models", "List the model profiles, prices and whether each backend is enabled.", {}, async () =>
    text(router.models()),
  );

  tool("check_guardrails", "Run the guardrail check on a text without calling any model.", { text: z.string() }, async (a: { text: string }) =>
    text(checkGuardrails(a.text)),
  );

  tool("get_metrics", "Request counts, blocked count, fallbacks, cost and latency percentiles.", {}, async () => {
    const { recent: _recent, ...rest } = router.metrics.snapshot();
    return text({ ...rest, upstreamBudget: router.budget() });
  });

  tool(
    "run_evals",
    "Run the fixed eval prompt set (routing and guardrail expectations). live=true also calls providers.",
    { live: z.boolean().optional() },
    async ({ live }: { live?: boolean }) => text(await runEvals(router, live === true)),
  );

  return server;
}
