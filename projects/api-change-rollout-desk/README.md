# API change rollout desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://api-change-rollout-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

One change to a shared API can break another team's service. This app compares a proposed
change with the current one, looks for listed callers it would break, plans the rollout and keeps
a person at the gate.

**Live demo: [api-change-rollout-desk.demo.tanglement.ai](https://api-change-rollout-desk.demo.tanglement.ai)**

The API, teams and traffic figures are invented. Publishing and rollout are simulated.

![A review naming the breaking changes and the affected teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-change-rollout-desk/docs/main.webp)

## Try it

1. Press "1. Rename a field, require region", then **Review change**. You see the breaking changes, the affected teams, a rollout plan and a notice to those teams.
2. Press **Approve and publish (simulated)**. It is approved to run beside the old version.
3. Choose a region with errors and press **Run rollout**. It rolls back there and later regions do not start.
4. Choose the "minor cleanup" change, review it and try to approve. The change is blocked and approval is refused.
5. Choose "3. Add a backups endpoint", review it, then press **Generate** to see tools for AI agents.

## What it does

| Part | What it does |
|---|---|
| Proposed change | Three samples, with an editable OpenAPI document |
| Review | Lists breaking changes, gateway rule failures, affected teams and a plan |
| Notice to consumer teams | Drafts a message with a model or a template |
| Human gate | Takes an approver name and records the decision |
| Regional canary | Simulates a rollout region by region |
| Tools for AI agents | Builds tool descriptions from the document |
| Checks on the checker | Runs labelled changes and bad notices through the same code |

## How the AI is kept honest

- **Code gives the verdict.** The model only writes the notice. Limit: impact is worked out against the listed callers, so a caller that is not listed is missed.
- **The description is not sent to the model.** It gets facts built from the findings. Limit: names from the edited document can appear in those facts.
- **The notice is checked.** Simple tests look at its digits, known team names, a few safety phrases and its last character. A draft that fails is swapped for the template. Limit: much that is wrong passes them.
- **Instructions aimed at a reviewer block the change.** The description and document are searched for a short list of phrases. Limit: other wording gets through.
- **Each decision is chained.** A record carries the hash of the one before. Limit: records are in memory and are lost on restart.

![A blocked change with a refused approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-change-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> D[Diff and gateway rules]
  D --> I[Caller impact and plan]
  I --> M[Model draft]
  M --> C[Notice check]
  C -->|fails| T[Template]
  I -->|no model| T
  S --> A[Approval records]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node, the built-in HTTP module |
| Page | One HTML file with its own script |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL` |
| Storage | In memory |
| Tests | Node's built-in test runner and an eval command |

## Run it

Needs Node 22.18 or newer.

```bash
npm ci
npm test
npm run eval
npm start
```

Then open http://localhost:8000. Without `LLM_GATEWAY_URL`, the template writes the notice.

## Technical details

- **Breaking changes:** it looks for removed operations and response fields, changed types, new required inputs, narrowed value lists and added scopes. It does not cover all of OpenAPI.
- **Gateway rules:** edited or new get, post, put, patch and delete operations are checked for security, scopes and a rate limit, a POST for an idempotency key, and a deprecated one for a sunset value.
- **Rollout:** error rates are made up by the page's region choice.
- **Privacy:** there is no sign-in and the approver name is free text. With a model set, a summary of the findings and the visitor's address are sent to the model endpoint.
- **Tests:** they cover the diff, the gate, the notice check and the eval cases.
- **Not included:** no real gateway, deploy or caller traffic.
