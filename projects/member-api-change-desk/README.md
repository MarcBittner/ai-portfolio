# Member API change desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-api-change-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A small edit to a shared member accounts API can break the mobile app or online banking. This app takes a proposed change and shows what breaks, which teams feel
it, how to roll it out, and whether it may be approved.

**Live demo: [member-api-change-desk.demo.tanglement.ai](https://member-api-change-desk.demo.tanglement.ai)**

All members, accounts, teams and traffic are invented.

![A proposed change judged safe only beside the old version, with the affected teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-api-change-desk/docs/main.webp)

## Try it

1. Press **1. Rename the balance field, require a funding account**. The verdict is to ship only beside the old version. Statements and online banking are listed with their daily calls and a rollout plan.
2. Press the sample numbered 2, the "minor cleanup" one. It is blocked. Press **Approve and publish (simulated)** and it is refused.
3. Press **3. Add a statements endpoint**, then **Approve and publish (simulated)**. It is approved, and each gateway route is listed with its scopes.
4. In the region list choose "errors in centralus", then press **Run rollout**. That region rolls back and the next one does not start.
5. Press **Generate** to see the tools an AI agent would get from this spec. Then press **Run evaluation** to see how the checker does on labelled changes and bad notices.

You can also open **Proposed OpenAPI document (editable)**, change it and press **Review change**.

## What it does

| Part | What it does |
|---|---|
| Proposed change | Samples, a description and the editable document |
| Findings and rollout plan | Breaking changes, gateway standards, affected teams with calls per day, and ordered steps |
| Notice to consumer teams | A model draft or a template |
| Human gate | A named approver, an approve button, a refusal for blocked changes, and a chained audit record |
| Regional canary | A simulated rollout through four regions that stops at a region with a high error rate |
| Tools for AI agents | Tool definitions built from the document |
| Checks on the checker | Labelled changes and bad notices run through the same code |

## How the AI is kept honest

- **Code decides the verdict.** A diff of the two documents looks for a set list of breaking changes and missing standards, and the model is only asked to write the notice. The limit: it misses changes outside that list, such as a new list of allowed values on an old input, a success code moved from 200 to 202, or a removed document-wide security rule.
- **The description you type is not sent to the model.** The model gets a fact list built from the findings. The limit: that list can quote field names and scope names from your document, so text planted there does reach it.
- **The draft is checked before it is shown.** It is replaced by the template if it uses the exact name of a known team that is not affected, leaves an affected one out, or uses a listed "safe" phrase about a change that hits a team. The limit: it does not check which team goes with which fact.
- **A blocked change is refused at approval and gets no agent tools.** The approve and tool requests each run the review again on the document they are sent. The limit: the approver name is typed and not verified.

![A blocked change with its warnings, findings and affected teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-api-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> D[Diff and standards]
  D --> R[Impact, verdict, plan]
  R -->|fact list| G[Model gateway, optional]
  G --> C[Notice check]
  C -->|fail| T[Template notice]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, run directly by type stripping, with no runtime dependencies |
| Page | One HTML file with its script inline |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | `node:test` and the built-in evaluation |

## Run it

Needs Node 22.18 or a later Node 22 release.

```bash
npm ci
npm run typecheck && npm test && npm run eval
npm start   # then open http://localhost:8000
```

## Technical details

- **Model calls:** the server posts to `/v1/chat/completions` at `LLM_GATEWAY_URL` with no key and no model name, so the gateway must accept that. Without it, the template notice is used.
- **Privacy:** the gateway also receives an `x-visitor-id` header built from the visitor's request. The audit trail is in memory, keeps the last 200 entries and is shared by all visitors.
- **Agent tools:** deletes are marked for a person; no tool is run.
- **Not included:** nothing is published or deployed. Rollout error rates are made up. The evaluation is not a measure of accuracy.
