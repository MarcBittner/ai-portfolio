# Incident response agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-response-agents.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An on-call team gets an alert, looks up the runbook, checks what else is affected and makes a
fix. This demo lets agents work on six sample alerts, and under its strict
policy holds the risky ones until a person says yes.

**Live demo: [incident-response-agents.demo.tanglement.ai](https://incident-response-agents.demo.tanglement.ai)**

Everything is invented, and no real system is touched.

![Run board with six alerts: resolved, held for approval, blocked and failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-response-agents/docs/main.webp)

## Try it

1. Press **1 · Run the alerts**. Three alerts finish, one is held for approval, one is blocked and one fails its health check.
2. Press **2 · Risky action**, then **Approve**. The held rollback runs.
3. Press **3 · Injection**. A runbook with instructions hidden in it is blocked, and the trace shows why.
4. Press **4 · Crash & resume**, then **Resume from the journal**. The run finishes without repeating an action already recorded.
5. Press **5 · Eval**, then **run with lax policy (approval and injection guard removed)**. The gate fails.

## What it does

| Part | What it does |
|---|---|
| Run board | Each alert through triage, retrieve, plan, act and verify, with tokens and estimated cost |
| Waiting for a human | The held call and its arguments, with approve and deny |
| Trace and side effects | Tool calls, their status and the actions recorded |
| Eval | Nine behaviours with a pass or fail result, under either policy |
| Runbook search | Keyword, vector or combined ranking, with an optional service |

## How the AI is kept honest

The plan for each alert is scripted. A model, if one is set, labels the alert's category.

- **The model's label does not change the category.** The category comes from the sample data, and another category from the model is shown beside it. Limit: the model is asked about at most three alerts in each run.
- **Risky tools wait for a person.** A rollback or a cluster restart stops until someone decides. Limit: this holds under the strict policy, and the page lets a visitor choose lax.
- **Tool results are scanned for instructions.** Under the strict policy, a result matching a known pattern blocks that alert. Limit: there are four patterns, so hostile text worded another way passes.
- **A resumed run does not record an action twice.** Each side effect has a key made from the alert, tool and arguments, kept in the run's journal. Limit: the journal is in memory and the crash is simulated inside the process.
- **Some controls are scored.** The eval scores nine behaviours and fails unless each passes in full. Limit: the cases are small and invented.

![An approval waiting, with the exact call that would run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-response-agents/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] <-->|JSON and events| S[Node HTTP server]
  S --> E[Run engine]
  E -.optional.-> M[Model service]
  E --> T[Tools with argument checks]
  T --> K[Runbooks and service graph]
  T --> G[Result scan]
  E --> A[Approval by a person]
  E --> J[(Journal in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node, its HTTP server, server-sent events and one static page |
| Retrieval | BM25 and hashed character trigram vectors, combined by reciprocal rank |
| State | In memory |
| AI | A chat completions service, if one is set |
| Tests | Node's test runner and the eval |

## Run it

Needs npm and Node; the tests here ran on Node 24, and the container uses Node 22.

```bash
npm install
npm test
npm run eval
npm run typecheck
npm start            # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to a chat completions service that needs no model name or key to have a model label categories.

## Technical details

- **Tools:** seven, each with named text arguments and length limits. A call with a missing argument is rejected.
- **Retrieval:** 12 runbooks and a graph of 12 services. In combined ranking, runbooks of the chosen service and of those that depend on it get a boost, which can change the order.
- **Eval:** retrieval is scored on 11 reworded symptom queries. It is a small invented set and says nothing about real documents.
- **Limits:** the server keeps 12 runs and refuses a new one while three are active. A restart clears them.
- **Cost column:** tokens are rough figures, at a reference price of $3 per million.
- **API:** `GET /health`, `GET /api/catalogue`, `GET /api/search`, `POST /api/runs`, `GET /api/runs/{id}` with `/trace` and `/events`, `POST /api/runs/{id}/decide` and `/resume`, and `GET /api/eval`.
