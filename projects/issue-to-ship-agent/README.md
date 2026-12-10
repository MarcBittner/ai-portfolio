# issue-to-ship-agent

![An outage report worked from evidence to a canary that reverts a bad fix](docs/screenshot.png)

A platform that deploys and observes AI agents gets four reports at once: stuck deploys, missing traces, a customer with timeouts, and "the dashboard feels slow". This is the product engineer's loop over them, written as a [Mastra](https://github.com/mastra-ai/mastra) workflow in TypeScript: rank them, gather evidence, decide what to do, draft the reply and the task brief for coding agents, wait for a person, then ship behind a canary that reverts itself.

**Live:** https://issue-to-ship-agent.demo.tanglement.ai · all data is synthetic; deploys and canaries are simulated.

## Try this (about three minutes)

1. **Open the top issue.** A release put full build logs into a Redis queue and ran it out of memory. Read the evidence and the decision (roll back), then press "Approve and ship".
2. **Run it again** with "ship a bad fix" ticked. The canary fails at 5% of traffic and reverts.
3. **Missing traces.** Also lines up with a release, but that release changed the schema, so the answer is to fix forward.
4. **Afternoon timeouts.** One tenant, a connection pool limit: a settings change.
5. **"Feels slow".** Nothing is broken yet, so the right move is a question to the customer, and no code changes.

The reply is drafted by a small free model, so the first draft can take up to a minute. The page says whether the model or the code wrote it.

## Why it is built this way

- The model writes words; code makes the call. Priority, blast radius and rollback-or-not come from the metrics and release times, so they are testable and the same every run.
- A draft that uses a number not found in the evidence is thrown away, as is a "question" that asks nothing.
- The workflow suspends before anything changes and resumes only once, so a double click cannot ship twice.
- "Move fast" is only safe with a small blast radius: 5%, 25%, 100%, with an automatic revert over 1% errors.

## Run it locally

```bash
cd projects/issue-to-ship-agent
npm ci
npm test
npm start            # http://localhost:8080
```

`LLM_GATEWAY_URL` points at any OpenAI-compatible endpoint. If it is down, the code writes the reply and the page says so.

## Technical details

- **Stack:** TypeScript on Node 22, `@mastra/core` (workflow, agent, tools), Zod, the built-in `http` server, one static page.
- **Workflow** (`src/workflow.ts`): `gather-evidence` (three tools: metrics, logs, releases) → `decide-in-code` → `draft-reply` (Mastra `Agent`) → `human-approval` (`suspend` / `resume`) → `canary-and-verify`.
- **Decision rules** (`src/decide.ts`): a release is suspect only if it hit the same service within 15 minutes before the first symptom; a suspect release with a schema change is fixed forward; a metric within 30% of baseline means ask first.
- **Model adapter** (`src/model.ts`): a small AI SDK language model over the gateway, so the answering tier can be shown on screen.
- **Limits:** run state is in memory (last 200 runs). A real version would use durable workflow storage and read from the actual metrics, log and deploy systems.
- **Tests** (`test/triage.test.ts`): each report's action, ranking, release timing, canary revert, suspend and resume, double approval, and both reply fallbacks.
- **Deploy:** one container, `GET /health`, `$PORT`, 384 MB.
