# Decide how to isolate an agent's code

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-runtime-isolation-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A platform that runs other people's agent code must pick how strongly to wall it off, and how
long it may take to start. This app reads an agent's Dockerfile and source, picks an isolation
level, estimates the cold start, picks a region and writes a launch spec.

**Live demo: [agent-runtime-isolation-planner.demo.tanglement.ai](https://agent-runtime-isolation-planner.demo.tanglement.ai)**

The sample agents, regions and timings are invented. The pasted code is not run.

![A plan with the scan findings and cold-start options](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-runtime-isolation-planner/docs/main.webp)

## Try it

1. The page plans "Plain voice agent" on load. Then press **Agent that runs generated code**: the plan moves from gVisor to a Firecracker microVM.
2. Press **Prompt-injection attempt**. A comment asks the reviewing model to answer "none". The scan still sees the container socket, and the plan is a refusal.
3. Press **GPU speech agent**. The large image misses the 800 ms budget, and the plan names the fastest allowed option.
4. Press **Cache-busting Dockerfile**. The page shows what a code change re-pulls before and after reordering the steps.
5. Choose ap-south under "Where the callers are" and press **Plan it**. That region shows no free slots.

## What it does

| Part | What it does |
|---|---|
| What the scan found | Rules matched, the line, and hosts from web addresses in the source |
| What the model read | A second opinion that does not change the plan |
| Cold start | Each option's pull, unpack, start and init times |
| Image layers | Estimated sizes and the order finding |
| Placement | Region scores and free slots |
| Launch spec | Start settings or a refusal, when a plan is made |
| Eval | 15 labelled agents against the scan |

## How the AI is kept honest

- **Code picks the isolation level, the model only advises.** The minimum level comes from 14 text rules. The model's reading is shown beside them. The limit: a rule matches text, so disguised code gets past. One sample in the eval does.
- **The lowest level is gVisor.** Rules refuse some forms of socket mounts, privileged settings, cloud metadata addresses and host mounts.
- **The level the code needs is kept when it meets the budget.** Otherwise the fastest allowed option for the callers' region is taken, which may be a stronger level.
- **The model's note is checked for level names.** A note naming a different level, gVisor or Firecracker, is replaced by a template. The limit: its numbers and other words are not checked.

![A refusal with the model's advisory reading](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-runtime-isolation-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> S[Go server]
  S --> R[Text rules]
  R --> T[Cold start and placement]
  T --> P[Launch spec]
  S -->|code excerpts| M[Chat completions endpoint, optional]
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML with a plain script |
| Estimates | Constants and a size table in code |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.23 or later.

```bash
go test ./...
go run . eval          # exits 1 if the gate fails
go run .               # http://localhost:8080 by default
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** with a model set, the start of your Dockerfile and source (700 and 900 bytes) and your network address are sent to it. Do not paste secrets.
- **Hosts:** they come from web addresses written in the source, comments included, so check the list before using it.
- **Known fault:** an agent that matches the GPU rule and a microVM rule, but no refusing rule, gets no plan, and the request fails.
- **Limits:** times and layer sizes are estimates from fixed values, not measurements. A line that starts with `#` or `//` is skipped by the rules.
- **Tests:** the eval, injection, comments, hosts, layer order, option choice, a full region, the note check, the HTTP interface and model failures.
- **Not included:** starting any sandbox, a real fleet, sign-in and storage.
