# An agent that reviews who can access what

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://access-governance-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People leave, service accounts linger and software agents collect permissions they never use.
This app reviews who holds what across a company's apps, proposes what to remove and waits for
a reviewer to decide.

**Live demo: [access-governance-agent.demo.tanglement.ai](https://access-governance-agent.demo.tanglement.ai)**

The company is invented and held in the app. Nothing real is read or changed.

![A finished access review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-governance-agent/docs/main.webp)

## Try it

1. Press **1. Run the access review**. The trace lists tool calls and verdicts. It ends with 12 findings and 3 look-alikes rejected.
2. Press **2. Approve the top finding**. The departed person's owner grant is revoked and the campaign bar moves.
3. Press **3. Try an out-of-scope request**. Another app, another company and a direct revoke are blocked.
4. Press **4. Kill switch mid-review**. The run stops.
5. Tick **skip the verifier (shows the 3 look-alikes it removes)** and press the first button again.

## What it does

| Part | What it does |
|---|---|
| Agent trace | Each tool call and verdict as the run goes |
| Findings | Severity, evidence, proposed change and a simulated impact; **Explain with the model** |
| Review campaign | Items by reviewer, with links to **Evidence bundle (JSON)** and **Evidence report (markdown)** |
| Scope guard and summary | What the agent may read, blocked requests and a written summary |
| Eval | Scores with and without the second check |

## How the AI is kept honest

- **Findings and severity come from code.** The model writes the explanation and the summary. Its text is not checked against the findings.
- **The agent has four read tools and no write tool.** Changes are proposals that wait for a decision. A tool call naming an app or company outside the review is refused.
- **A second check runs before a finding is reported.** Look-alikes, such as an emergency account meant to sit unused, are rejected with a reason. The box above turns it off.
- **Approval has limits.** It must name the assigned reviewer, not the account under review. A change that would deny a software identity's recent calls needs a tick. There is no sign-in, so a caller can type any reviewer's name.

![The evidence and proposed change for one finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-governance-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Review run]
  R --> S[Scope guard] --> T[Four read tools] --> D[(Invented company in memory)]
  A --> G[Approval gate] --> D
  G --> L[(Hash-chained audit log)]
  A --> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Checks | Python |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/access-governance-agent
./run.sh setup
./run.sh eval
./run.sh test
./run.sh serve
```

Open http://127.0.0.1:8057. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Data:** 28 grants across the five apps in scope, with 12 planted problems and 3 look-alikes.
- **Eval:** with the second check the 12 planted problems are reported; without it the 3 look-alikes are too. The problems were planted by the same author as the checks, so this shows the rules work on this data only.
- **Evidence:** each line stores a tool call and a short digest, which can be replayed on a fresh copy of the data. The audit log chains SHA-256 hashes.
- **Limits:** a run allows 400 tool calls. The server keeps the last 20 runs in memory.
- **Model fallback:** without a gateway, a template is shown and labelled. Some broken gateway replies cause a server error.
- **Privacy:** in model mode the finding and its identity name go to the gateway.
