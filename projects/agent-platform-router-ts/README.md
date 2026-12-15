# agent-platform-router-ts

One front door for every model call a company's AI features make. A request comes in, a guardrail check runs before any provider is touched, the router ranks the available models for that kind of task and goal, tries the best one, falls back to the next if it fails, and records what it cost and how long it took. The same tools are exposed over the Model Context Protocol so an agent can use the platform without a custom client.

**Live demo:** https://agent-platform-router-ts.demo.tanglement.ai

## Try it (about 3 minutes)

1. Open the live page and press **Send through router** with the sample ticket. The result lists the ranking of every model, each attempt, the answer, its cost and its latency.
2. Choose **Break the top-ranked model** and send again. The first attempt shows an injected failure and the router answers from the next model; the metrics count one fallback.
3. Press **Sample: card number** and send. The request is blocked before any provider is called, with the rule that fired. Try **Sample: injection** too.
4. Press **Run evals**. Eight fixed prompts check that the routing picks the expected model class for the task and objective, and that the three guardrail cases are blocked. **Run live** repeats it with real provider calls.
5. Open `/metrics` for Prometheus text, or the Observability panel for cost, p50 and p95 latency and per-model calls.
6. Press **Call list_models over MCP**, or point any MCP client at `/mcp`.

## What is real and what is simulated

- Real: the TypeScript service, the Vercel AI SDK calls (`generateText` through an OpenAI-compatible provider to the shared free LLM gateway), the AWS Bedrock provider adapter, the MCP server, the guardrails, the ranking and fallback logic, the eval runner and the metrics.
- Model profiles: `small-fast`, `mid-balanced` and `large-quality` all reach the shared free gateway, which answers from a cache, a free hosted model or a small CPU model. They differ in how much output the router allows (50, 120 or 160 tokens). The prices and quality scores in `src/models.ts` are a fixed profile table, so the cost column is a worked example, not a bill.
- Bedrock is behind a provider flag. With `PROVIDER=bedrock` and AWS credentials in the environment the `bedrock-claude` profile joins the ranking. The live demo runs without it: no AWS key is configured on the demo host, so that profile is shown as disabled in `/v1/models`.
- Spend cap: at most 300 upstream calls per process and 20 per visitor; an exhausted cap makes the router fall through to the offline template.

## Why it is built this way

- Guardrails run first and are pure functions of the prompt (Luhn-checked card numbers, SSNs, cloud keys, instruction-override phrases, length), so a blocked request costs nothing and cannot reach a provider.
- Routing is a pure function of task class, objective and token estimate. The eval set pins that behaviour, so changing a price or a quality score shows up as a failing eval rather than a surprise.
- The MCP server is stateless streamable HTTP, built per request, so it scales out without sticky sessions.
- Providers sit behind one `Completer` interface; the tests use fakes, so the whole router is tested without the network.

## Run locally

```bash
cd projects/agent-platform-router-ts
npm install
npm test
LLM_GATEWAY_URL=http://localhost:8080 npm start   # without it only the offline template answers
```

## Technical details

- Node 22.18+ runs the TypeScript sources directly (type stripping); `npm run typecheck` is the compiler gate and the Dockerfile runs it with the tests before the runtime image is built.
- Endpoints: `GET /`, `GET /health`, `POST /v1/complete` (`prompt`, `task`, `objective`, `maxTokens`, `breakModels`, `dryRun`), `GET /v1/models`, `GET /eval[?live=1]`, `GET /metrics`, `GET /api/metrics`, `POST /mcp`.
- MCP tools: `route_completion`, `list_models`, `check_guardrails`, `get_metrics`, `run_evals`.
- Environment: `LLM_GATEWAY_URL`, `PROVIDER` (`bedrock` to enable the adapter), `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `BEDROCK_MODEL_ID`, `UPSTREAM_BUDGET`, `MAX_TOKENS_CAP`.
