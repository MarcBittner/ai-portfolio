# Agent Deploy Delivery Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-deploy-delivery-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When software agents set up a customer's service in the cloud, an engineer still has to check the
work and decide when it ships. This app shows that job: review what the agent wrote, unblock it,
approve the release and read the test afterwards.

**Live demo: [agent-deploy-delivery-console.demo.tanglement.ai](https://agent-deploy-delivery-console.demo.tanglement.ai)**

The customers are invented, and the cloud, build and release are simulated.

![Three customers and the review checklist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deploy-delivery-console/docs/main.webp)

## Try it

1. Press **1. Portfolio of outcomes** to reset. Each of three customers has a bar from intake to smoke test.
2. Press **2. Marlow: clean rollout to live**. All 19 checks pass, the button approves for you, and the smoke checks pass.
3. Press **3. Quill: the agent gets stuck**. The build is rejected by a private package registry, the workaround puts a token into the image, and apply is not offered.
4. Press **4. Quill: unblock it and ship**. A hint about a secret mount gives the agent a new approach, and it goes live.
5. Press **5. Tidewater: live, smoke test fails**, then **6. Tidewater: approve the fix**. A health check asks for a path the app does not serve, and an alias route fixes it.

## What it does

| Part | What it does |
|---|---|
| Portfolio: customer outcomes from intake to live | Where each customer stands, stage by stage |
| Plan and risks | Tasks, and risks with their sources in call notes and the repository |
| Agent work | Build attempts, the point where it is stuck, and your hint |
| Your review checklist | 19 checks on the Dockerfile, infrastructure code and pipeline, with the files |
| Deploy: plan, approval, apply | Plan hash and the approval |
| Post-deploy smoke checks and diagnosis | Four tests, a log and a proposed fix |
| Update for the customer | A short status message |
| Eval | 19 broken versions of the files, to see that the checklist catches them |

## Why it is built this way

- **The agent stops when it runs out of ideas.** It has a fixed list of strategies and then says it is stuck. The limit: your hint is matched by keywords, so "do not use a secret mount" also unblocks it.
- **Apply waits until no check fails.** The server runs the checks again when you approve. The limit: the checks read text with patterns, not a real parser, and one health path is out of their sight.
- **An approval is tied to one plan.** It carries a hash of the generated files, and a changed plan is refused. The limit: there is no login, the name is free text, and the guided buttons approve for you.
- **A smoke test follows the release.** The checklist cannot see the health path of a target group owned by the customer, and this test does. The limit: it is simulated from the generated files, the call notes and the repository.
- **A model may suggest or word, and code checks it.** A hint must be the safe option, an update may not add new digits, and an explanation must contain a keyword for the cause. The limit: meaning is not checked.

![The agent stuck on a private registry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deploy-delivery-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[Facts from notes and repository]
  F --> G[Agent writes files]
  G --> C[Review checks]
  C --> D[Plan, approval, apply]
  D --> S[Smoke test and diagnosis]
  A -.-> M[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file |
| Files the agent writes | Dockerfile, ECS Fargate infrastructure code, a deploy workflow |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/agent-deploy-delivery-console
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8023
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route, then tick the model box.

## Technical details

- **Privacy:** with the box ticked, status text, failure evidence or the stuck question can be sent to the gateway, with a visitor address.
- **State:** no database. The page keeps hints, patches and approvals, and the server recomputes the run from them.
- **Secrets check:** it looks for named patterns such as an `ARG` token, so it is not a secret scanner.
- **Diagnosis:** six failure signatures; only the health path one has a code fix.
- **Eval:** 21 labelled facts, the 19 broken versions, 10 sample logs and agent and approval cases. They were written with the rules, so they guard against regressions only.
- **Not included:** no real cloud account, no real build and no real release.
