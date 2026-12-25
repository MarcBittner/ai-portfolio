# Issue to ship

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://issue-to-ship-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Mastra](https://img.shields.io/badge/Mastra-workflow-000000)](https://github.com/mastra-ai/mastra)

A company that runs software agents for customers gets four problem reports at once.
This app ranks them, gathers evidence, picks a next step and drafts a reply. It waits for
a person before it tries the fix on a small share of traffic.

**Live demo: [issue-to-ship-agent.demo.tanglement.ai](https://issue-to-ship-agent.demo.tanglement.ai)**

The reports, metrics and logs are invented. Releases and traffic rollout are simulated.

![The ranked reports beside the evidence and decision for stuck deploys](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/issue-to-ship-agent/docs/main.webp)

## Try it

1. Press the top report, the stuck deploys. The page shows its evidence, the decision to roll back and a drafted reply.
2. Press **Approve and ship**. The fix passes each stage of the rollout.
3. Press **Run this issue again**, tick **ship a bad fix**, then press **Approve and ship**. It reverts at the first stage.
4. Press the report about missing traces. The release changed the data schema, so the decision is to fix forward.
5. Press the report that the dashboard feels slow. Nothing is broken yet, so the step is to send a question.

The draft uses a small free model and can take a while. The page says whether the model or code wrote it.

## What it does

| Part | What it does |
|---|---|
| Ranked reports | Four reports, sorted by priority, with blast radius and next step |
| Evidence | Metrics, log lines and releases for the report |
| Decision | Roll back, fix forward, change a setting or ask the customer, with reasons |
| Drafts | A reply to the customer and a task brief for coding agents |
| Approval and canary | Approve or hold. An approved fix gets a simulated rollout in up to three stages |

## How the AI is kept honest

- **The model writes the reply, code picks the step.** Priority, blast radius and the next step come from fields of each report: metrics, tenant counts, release times and a few flags. The task brief is also written by code.
- **A reply with a new figure is thrown away.** Code writes the reply instead if the model's digits are not found in the facts it was given. The check is loose: commas are ignored, and wrong statements and numbers in words pass.
- **A question must ask something.** When the step is to ask the customer, a draft with no question mark is replaced. It does not judge what is asked.
- **The workflow waits for approval.** It stops before the rollout and a run resumes once. A second request to resume the same run gets an error.
- **A bad rollout reverts.** The stages are 5, 25 and 100 percent of traffic, and errors over 1 percent stop it. The error rates here are sample values, not measurements.

![A rollout of a bad fix reverted at the first stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/issue-to-ship-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> G[Gather evidence]
  G --> D[Decide in code]
  D --> R[Draft reply]
  R -->|wait for a person| A[Approval]
  A --> C[Simulated canary]
  R --> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, built-in HTTP server, one HTML page |
| Workflow | Mastra workflow, agent and tools, with Zod schemas |
| Model | A chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.13 or later.

```bash
npm ci
npm test
npm start    # http://localhost:8080
```

Without `LLM_GATEWAY_URL` the server calls the demo's model gateway. If the call fails, code writes the reply.

## Technical details

- **Release timing:** a release is suspect only if it reached the same service at most 15 minutes before the first symptom.
- **Schema changes:** a suspect release that changed the schema is not rolled back.
- **Ask first:** the step is a question when the worst metric is under 1.3 times its baseline, with a baseline under 0.5 counted as 0.5.
- **State:** the last 200 runs can be approved. Runs are held in memory and lost on restart.
- **Limits:** the four reports are fixed. Nothing reads real metrics, logs or deploy systems.
