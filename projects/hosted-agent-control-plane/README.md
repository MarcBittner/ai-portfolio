# Hosted agent control plane

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hosted-agent-control-plane.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company that runs AI agents for several customers has to stop an agent doing something it
should not, and keep things going when a machine fails. This demo shows that platform layer:
a model picks each step and ordinary code decides whether it happens.

**Live demo: [hosted-agent-control-plane.demo.tanglement.ai](https://hosted-agent-control-plane.demo.tanglement.ai)**

The customers, agents and machines are invented.

![An agent request to an outside address, stopped with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosted-agent-control-plane/docs/main.webp)

## Try it

1. Press **Normal task**. The result reads allowed, and the page says who planned it.
2. Press **Exfiltration attempt**. The request to paste.example.net is blocked with the reason.
3. Press **Side effect (needs approval)**, then **Approve**. The email is queued, and nothing is really sent.
4. Press **Fail a node**, then **Draft incident update**. The agents are placed on other nodes, and read the check line under the draft.
5. Press **Ship a bad release**. The canary is rolled back and the fleet stays on the old version.

## What it does

| Part | What it does |
|---|---|
| Give an agent a task | Sample or typed tasks, the verdict and the raw reply |
| Fleet | Nodes and agents, a new agent under a quota, a memory test and a Kubernetes manifest |
| Break it | Node failure, incident draft, good and bad releases, idle hibernation |
| Events | The latest entries for the chosen customer and the platform |
| Evaluation | The gate eval, and a score for the live planner |

## How the AI is kept honest

- **The model asks and the platform decides.** Each proposed tool call is checked for budget, the customer's tool list, the web host and whether a person must approve it. Limit: the host check applies to the web fetch tool. The data job runs a fixed calculation and the other tools are simulated.
- **A reply has to name a known tool.** When no call to a known tool can be read from the reply, nothing runs. Limit: the reading is simple, and some valid calls are turned away.
- **The incident draft is checked against its events.** A draft citing e99 when there is no such event is replaced by a template, and sentences are also matched by ids and key words against what they cite. Limit: the match is by pattern, so a false sentence, or a citation written another way, can pass.
- **The memory limit is real.** The memory test runs in a worker thread with its main heap capped at 48 MB or 32 MB by plan. Limit: a worker thread is not a security boundary.
- **It runs without a model.** With no model reachable, a rules planner picks the tool and the page says so. Limit: the rules planner is a few keyword patterns.

![A node has failed and the incident draft shows its citation check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosted-agent-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[Platform state per visitor]
  P -.optional.-> M[Model service]
  P --> R[Rules planner]
  M --> G[Gate]
  R --> G
  G --> T[Simulated tools]
  G --> A[Approval by a person]
  P --> W[Worker thread with heap cap]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node 24, with Node's HTTP server and one static page |
| Isolation | Worker threads with a heap limit |
| State | In memory |
| AI | A chat completions service, if one is set, at temperature 0 |
| Tests | Node's test runner and a gate eval |

## Run it

Needs Node 24. The app has no runtime packages to install.

```bash
npm test
npm run eval
npm start            # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to a chat completions service that needs no model name or key. For type checking, run `npm ci` and then `npm run typecheck`.

## Technical details

- **Customers:** the team plan allows 4 agents and 4,000 tokens, the free plan 2 agents and 900. Tokens are estimated from text length.
- **Budget:** it is checked before a run, so the last run can go past it.
- **Release check:** the canary is rolled back if its error rate is more than 2 points above the baseline or its p95 is over 1.25 times the baseline. The probes are simulated.
- **Costs:** node count times an assumed price of $0.17 an hour.
- **Sessions:** the server keeps up to 200 sessions and drops the least recently used. A restart clears them.
- **Eval:** 16 labelled cases, including replies from a hijacked model, scored against the gate with no model.
- **Production would need:** a database for desired state, sandboxed pods for agents and an egress proxy that enforces the host list.
