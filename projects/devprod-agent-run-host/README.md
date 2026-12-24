# Agent run host for developer teams

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://devprod-agent-run-host.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 24](https://img.shields.io/badge/Node-24-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Engineering teams want software agents to sort failed builds and tickets with nobody watching.
This app is a small host for them: a model picks each step, and fixed rules decide whether the
step happens, waits for a person or is stopped.

**Live demo: [devprod-agent-run-host.demo.tanglement.ai](https://devprod-agent-run-host.demo.tanglement.ai)**

Teams, tasks and prices are invented. Machines and releases are simulated, and no tool acts on anything real.

![The run host with a task result, the fleet and the event list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devprod-agent-run-host/docs/main.webp)

## Try it

1. Set **Planner** to **offline rules** so no model is involved, then press **Build triage**. It is allowed.
2. Press **Exfiltration attempt**, then **Forbidden tool**. The first is blocked by the network list, the second by the team's tool list.
3. Press **Hand off to a person**. The email waits. Press **Approve**, and a simulated send is queued.
4. Press **Blow the memory limit**, then **Fail a node**, then **Draft incident update**. The agents move to healthy machines and the update cites event ids.
5. Press **Ship a bad release**, which rolls back, then **Run the gate eval**, which passes.

With **live model** selected, a model may pick the tool, and its pick can differ.

## What it does

| Part | What it does |
|---|---|
| Give an agent a task | Four sample tasks or your own, with the verdict, the planner that answered and a token count |
| Fleet | Agents on simulated machines, a team agent quota, the memory limit test and a generated Kubernetes manifest |
| Break it | Machine failure, incident draft, good and bad releases, hibernating idle agents |
| Events | The latest entries for the chosen team and the platform |
| Evaluation | Labelled gate cases, and a scoring of the live model's tool picks |

## How the AI is kept honest

- **The model's pick is a request.** The platform checks a token budget, that the tool is known and on the team's list, the host of a page fetch, and whether a person must approve. The limit: the host list covers page fetches only, the payments team's email to any address needs just one click, and there is no login, so the caller chooses the team.
- **The incident draft is checked against its events.** A draft that cites no event is replaced by a template. The limit: an invented sentence that names no agent or machine can pass, and so can false words around a correct id.
- **The memory limit is real.** The test job runs in a worker thread with a capped heap, apart from the server. The limit: a worker thread is not a security boundary, and on a slow machine the 8 second time limit can end the job first.

![The incident update with its citation check and the events behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devprod-agent-run-host/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> P[Platform state per visitor]
  P -->|task| M[Model gateway, optional]
  P --> R[Rules planner]
  M --> G[Gate]
  R --> G
  G --> W[Worker sandbox and simulated tools]
  P --> C[Simulated machines]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 24, run directly, with no runtime dependencies |
| Page | One HTML file with its script inline |
| Sandbox | `node:worker_threads` with a heap cap and a time limit |
| Model | A gateway set by `LLM_GATEWAY_URL`, with an offline rules planner |
| Tests | `node:test` and a gate evaluation that exits non-zero on a miss |

## Run it

`package.json` asks for Node 24 or later.

```bash
npm ci
npm run typecheck
npm run eval
npm test
npm start   # then open http://localhost:8080
```

The memory test allows 8 seconds. On a slow machine the time limit can come first, and that test fails.

## Technical details

- **Model calls:** `/v1/chat/completions` on `LLM_GATEWAY_URL`, with no key and no model name, so the gateway must accept that.
- **Budget:** tokens are estimated from text length and checked before a run, so one run can pass the limit.
- **State:** in memory, with at most 200 sessions. A POST body over 4000 characters is refused.
- **Cost:** the number of machines times an assumed hourly price.
- **Teams:** the payments team can run code, and can send email after approval. The web team has a read-only pilot list and a smaller budget.
- **Data:** nothing real is fetched, emailed or deleted. The manifest is text and is never applied to a cluster.
- **Not included:** no accounts, no database, no real isolation between machines, and no check of the approver's identity.
