# Integration drift desk for partner CRM changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://integration-drift-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

When a sales software vendor changes its API, a customer's data sync can stop working. This app
takes a proposed change and shows which integrations it breaks, how to roll it out, and whether
it may be approved.

**Live demo: [integration-drift-desk.demo.tanglement.ai](https://integration-drift-desk.demo.tanglement.ai)**

All customers, traffic and endpoints are invented.

![A proposed change judged safe only beside the old version, with the affected integrations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-drift-desk/docs/main.webp)

## Try it

1. Press the sample numbered 1, the field rename. The verdict is to ship only beside the old version. Salesforce sync and HubSpot sync are listed with daily calls and a plan.
2. Press the sample numbered 2, the "minor cleanup" one. It is blocked. Press **Approve and publish (simulated)** and it is refused.
3. Press the sample numbered 3, the notes endpoint, then **Approve and publish (simulated)**. It is approved, and each gateway route is listed with its scopes.
4. In the region list choose "errors in eu-west-1", then press **Run rollout**. That region rolls back and the next one does not start.
5. Press **Generate** to see tool definitions for an AI agent. Then press **Run evaluation** to see labelled changes and bad notices go through the checker.

You can also open **Proposed OpenAPI document (editable)**, change it and press **Review change**.

## What it does

| Part | What it does |
|---|---|
| Proposed change | Samples, a description and the editable document |
| Findings and Rollout plan | Breaking changes, gateway standards, affected teams with calls per day, and ordered steps |
| Notice to affected customer integrations | A model draft or a template |
| Human gate | A named approver, an approve button, a refusal for blocked changes, and a chained audit record |
| Per-environment canary | A simulated rollout through four regions that stops at a region with a high error rate |
| Tools for AI agents | Tool definitions built from the document |
| Checks on the checker | Labelled changes and bad notices run through the same code |

## How the AI is kept honest

- **Code decides the verdict.** A diff of the two documents looks for a set list of breaking changes and gateway standards, and the model is only asked to write the notice. The limit: it misses some changes, such as a removed document-wide security rule, a new list of allowed values on an old input, or a success code moved from 200 to 202.
- **The description you type is not sent to the model.** The model gets a fact list built from the findings. The limit: that list can quote field names, scope names and type values from your document, so text planted there does reach it.
- **The draft is checked before it is shown.** It is replaced by the template if it uses the exact name of a known team that is not affected, leaves an affected one out, or uses a listed "safe" phrase about a change that hits a team. The limit: it does not check which team goes with which fact.
- **Approval and agent tools run the review again.** Each reviews the description and document it is sent, and refuses a blocked result. The limit: a change blocked only for its description passes if the request leaves the description out, and the approver name is typed and not verified.

![A blocked change with its warnings, findings and affected integrations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-drift-desk/docs/after.webp)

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

`package.json` asks for Node 22.18 or later.

```bash
npm ci
npm run typecheck && npm test && npm run eval
npm start   # then open http://localhost:8000
```

## Technical details

- **Model calls:** the server posts to `/v1/chat/completions` at `LLM_GATEWAY_URL` with no key and no model name, so the gateway must accept that. Without it, the template notice is used.
- **Privacy:** the gateway also receives an `x-visitor-id` header built from the visitor's request. The audit trail is in memory, keeps the last 200 entries and is shared by all visitors.
- **Impact:** a type change to a request body field is reported, but no team is listed for it.
- **Agent tools:** deletes are marked for a person; no tool is run.
- **Not included:** nothing is published or deployed. Rollout error rates are made up. The evaluation is not a measure of accuracy.
