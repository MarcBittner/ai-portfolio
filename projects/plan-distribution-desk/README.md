# Plan distribution desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plan-distribution-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-4169E1)](https://github.com/pgvector/pgvector)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Retirement plan teams get loan and withdrawal requests as free text, and each one has to be
checked against the plan document before money moves. This app reads a request, checks it,
cites the plan section behind each result, and leaves the approval to a person.

**Live demo: [plan-distribution-desk-demo.tanglement.dev](https://plan-distribution-desk-demo.tanglement.dev)**

The plan, the participants and the messages are invented.

![The request queue with four routes, and the checks for one request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plan-distribution-desk/docs/screenshot.webp)

## Try it

1. Under **New request**, press **Loan over the limit**, then **Read and check**. The new request is routed **Not allowed by plan**, and check 7.3 shows the limit of $20,000 and why the request is over it.
2. Press **Approve** on that request. The app refuses, because a check failed.
3. In the **Queue**, press **Open** on the Priya Raman row for $18,000. The bank account number is masked, and the route is **Compliance review**. Press **Approve** and you are refused until you change **Signed in as** to **Compliance**.
4. Open **Ask the plan**, keep the question `What counts as a hardship?` and press **Ask**. You get a cited answer, or a note saying why there is none, and the plan sections found either way.
5. Open **Audit log**. The chain checks out, and a copy with one row edited fails. **Reset** on the Requests tab starts your queue over.

## Screens

| Screen | What it does |
|---|---|
| Requests | New request, the queue with its route, checks with plan sections, workflow steps, draft reply, approve or return |
| Ask the plan | A question about the plan, answered from the sections found |
| Quality | Keyword reader scores on labelled messages, and model calls with latency, rejections and failures |
| Audit log | Hash-chained record of reads, approvals, returns and refused approvals |

## How the AI is kept honest

- **The model reads the request; code decides the route.** It returns four fields (type, amount, reason, payment choice). Plan terms are checked in TypeScript. A wrong reading can still mislead the checks, which is why a person approves.
- **An amount the participant did not write is rejected.** The reply must match the schema and the amount must appear in the message. It does not catch the wrong one of two amounts that are both there.
- **Two readings are compared.** A keyword reader reads the same message. Where the two differ, a request that would have passed goes to Compliance. Both can be wrong in the same way.
- **Identifiers are masked before storage and before the model.** Email, US social security, phone, date of birth and account number patterns are replaced. Names and street addresses are not detected.
- **An answer is shown only if it cites sections that were retrieved.** A number missing from the cited sections also rejects it. This checks citations and numbers, not the meaning of the sentence.

![The checks on a loan that is over the limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plan-distribution-desk/docs/screenshot-checks.webp)

## Architecture

```mermaid
flowchart LR
  B[React app] --> F[Fastify API]
  C[MCP client] -->|POST /mcp| F
  F --> M[Mask identifiers]
  M --> L[Model gateway]
  M --> K[Keyword reader]
  L --> R[Plan rules in TypeScript]
  K --> R
  F --> P[(PostgreSQL with pgvector)]
  R --> P
```

## Stack

| Part | Choice |
|---|---|
| API | Fastify with request schemas |
| Data | PostgreSQL 16: requests, plan sections, audit log, model call records |
| Search | pgvector cosine distance on hashed word vectors, plus PostgreSQL full-text rank |
| Model | An OpenAI-compatible gateway, set by `LLM_GATEWAY_URL` |
| Screen | React and Vite |
| Tests | Vitest with a real PostgreSQL |

## Run it

Needs Docker.

```sh
docker build -t plan-desk .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai plan-desk
```

Open http://localhost:8080. Leave out `LLM_GATEWAY_URL` to run on the keyword reader alone.

## Technical details

**Workflow.** Five recorded steps: mask, read, find plan text, check rules, draft reply. The draft is not sent anywhere.

**Roles.** Participant services can submit, approve requests that are ready, and return. Compliance can also approve requests held for review. The auditor reads, with names and messages hidden. The role is chosen from a list so you can try each one. It is not authentication.

**MCP.** `POST /mcp` speaks JSON-RPC with two read-only tools: `search_plan_document` and `list_requests`, which returns no names or message text. It has no tool that writes.

**Search.** The vectors are hashed word counts, not a learned embedding model. It matches words, not meaning.

**Audit log.** Each row's SHA-256 covers the row and the hash before it, and a database trigger blocks updates. Removing the newest rows would not be detected without an outside copy of the last hash.

**Evals.** The test suite runs 20 labelled messages through the keyword reader and the rules, and fails if a route or field changes. The messages were written alongside the reader, so the score guards against regressions and does not measure accuracy on new text. The model is not scored.

**Limits.** Each visitor gets a separate queue, up to 40 requests. Plan terms are simplified and are not tax or legal advice. In the live demo the model is free and sometimes slow or small; the screen says which one answered. Use invented details when you type.
