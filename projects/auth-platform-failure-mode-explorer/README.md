# Try out a sign-in outage before it happens

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://auth-platform-failure-mode-explorer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When the service that signs people in breaks, many apps stop working at once. This explorer
shows who a failure would hit in a model of such a service, what would help, and what an
automated diagnosis finds.

**Live demo: [auth-platform-failure-mode-explorer.demo.tanglement.ai](https://auth-platform-failure-mode-explorer.demo.tanglement.ai)**

All tenants, telemetry and incidents are invented. Actions are simulated.

![A key rotation failure marked on the dependency map, with its effect](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auth-platform-failure-mode-explorer/docs/main.webp)

## Try it

1. Press **1. Inject a key rotation**. The page shows 33.24% of requests failing and 76.9% of the monthly error budget spent.
2. Under the mitigations, on the first change, press **Propose**, then **Approve**, then **Execute**. The failing share after the change drops to 0%, and the audit log lists the three steps.
3. Press **3. Diagnose a rate-limit storm**. Read what the agent checked and click an evidence chip to see the query and result.
4. Press **4. Diagnose a false alarm**. Only a test probe is failing, so it recommends no change.
5. Press **5. Agent access under failure**. A billing agent's write is denied while the platform is degraded.

## What it does

| Part | What it does |
|---|---|
| Inject a failure | Marks the failed component, then shows each request type and tenant and how much error budget is spent |
| Diagnose an incident | Checks an incident against the telemetry and links the evidence |
| What may an AI agent do? | Answers allow, deny or needs human, with the rule that decided |
| Eval | Scores the diagnosis on generated variants of six incident types |

## How the AI is kept honest

- **Code names the cause, not the model.** A cause is named only when exactly one of five hypotheses passes all three of its checks. Limit: the incidents are generated from the same model the agent tests against.
- **The model only rewrites a note.** Code computes the facts and figures before the model sees them. Limit: the reply's meaning is not checked, and the check on its numbers is crude.
- **Execute needs a recorded approval.** The server refuses it unless an approval exists for that session and change. Limit: there is no sign-in, so any caller can approve. The **2. Fix it (needs approval)** button approves for you.
- **Agent access is deny by default.** An unknown agent or action, a missing scope, or a tenant outside the agent's list is denied. Limit: the support agent may act on a tenant that does not exist, such as t99. The check only answers a question and guards no real system.

![A diagnosis with its checks and evidence chips](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auth-platform-failure-mode-explorer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulation of tenants and dependencies]
  A --> D[Diagnosis agent]
  S --> T[Generated telemetry]
  T --> D
  D --> R[Runbook search]
  A --> P[Agent access rules]
  A -->|note rewrite| M[Model gateway, optional]
```

Each request type lists the components it depends on. A mitigation changes the model, such as a dependency setting, the failed share or how long it lasts, and the model is run again.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with inline SVG and script |
| Runbook search | BM25, written in Python |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/auth-platform-failure-mode-explorer
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo     # the six incidents in the terminal
./run.sh serve    # http://127.0.0.1:8057
```

Without `LLM_GATEWAY_URL` the note is written by rules and the page says so.

## Technical details

- **Privacy:** when a model is asked for a note, the gateway receives the computed facts and the address the request reports for the visitor.
- **Model of the platform:** 11 components, seven request types with traffic weights, and six tenants. The error budget is for 99.99% availability over 30 days.
- **Telemetry:** 60 one-minute samples for each incident, with an unrelated deploy added as a decoy. The variant number changes onset and noise.
- **Limits:** the simulation has no queueing or retries. Use it to reason about which things depend on which, not to predict numbers for a real platform. Approvals and the audit log are held in memory for up to 300 sessions.
- **Eval:** the eval command runs twelve variants of each incident type, checks evidence links, mitigations and sample access decisions, and passes only if each type is at least 0.95 accurate and the other checks hold.
- **Not included:** no connection to a real metrics store, log store or deploy system.
