# Durable Runtime Fleet Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://durable-runtime-fleet-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Setting up a customer in their own cloud account takes several steps, and the worker doing it
can die halfway. This app kills a worker at the worst moment and shows whether the job
finishes cleanly or leaves half-built things that cost money.

**Live demo: [durable-runtime-fleet-lab.demo.tanglement.ai](https://durable-runtime-fleet-lab.demo.tanglement.ai)**

All customers are invented. The workers and the cloud are simulated.

![A finished run after a worker was killed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-runtime-fleet-lab/docs/main.webp)

## Try it

1. Leave **Durable (journal + idempotency keys)** selected and press **Start with scripted pod kill**. pod-2 dies, pod-2b takes over, and 6 of 6 jobs finish with no duplicate resources and one repeated call answered without creating anything.
2. Choose **Naive retry (no journal)** and press the same button. 5 of 6 finish, 4 resources are left over at 32.60 dollars a month, and the burn rate reads 3.33x.
3. Press **Start without a fault**, then press `pod-0` under **Kill a pod:** at once, while the run is going.
4. When the run ends, press **Explain this incident**, then **Triage this alert** on one of the four alerts. A label says whether a model or rules answered.

## What it does

| Part of the page | What it does |
|---|---|
| Fleet | Shows each pod, its jobs and how far each step has got |
| Customer cloud and SLO | Counts calls and duplicates, shows leftovers (final once the run ends) and the error budget |
| Event log | Lists starts, kills, replays, recoveries and failures with times |
| On-call copilot: incident summary | Sums up a finished run |
| On-call copilot: alert triage | Picks one of four runbook actions for a sample alert |

## How the AI is kept honest

- **The model is handed computed counts.** Code counts the outcome and sends those facts. A summary is thrown out if a number in it, written with the digits 0 to 9 and read with commas dropped, is not among those facts. The limit: numbers written as words or other numerals pass, and so does a wrong sentence that reuses a listed number.
- **A runbook answer has to name one known action.** A reply is used only if exactly one of the four action ids appears in it, matched as case-sensitive text; otherwise keyword rules choose. The limit: "do not do X" still counts as naming X, and no action is carried out.
- **It works without a model.** With no gateway, a busy one or an error, rules write the text and the page says so. The limit: the rule baseline is a short keyword list.
- **In durable mode a killed pod does not repeat a cloud effect.** Each call has a key made from the job and step, and a finished step is read from the journal. The limit: this relies on the cloud honoring the key, here a simulation, and the journal is in memory.

![A naive retry with leftover resources and a failed job](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-runtime-fleet-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|polls JSON| S[Go HTTP server]
  S --> E[Engine: pods and reconciler]
  E --> J[Journal in memory]
  E --> C[Simulated cloud]
  S --> P[Copilot]
  P -.optional.-> G[Chat-completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library |
| Page | One HTML file with an inline script, embedded in the binary |
| AI | A chat-completions gateway if you set one, for the summary and triage |
| Data | In memory |
| Container | Docker, distroless image |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/durable-runtime-fleet-lab
go test ./...
go run ./cmd/fleetlab eval   # exits 1 if a durability, naive-mode or triage check fails
go run ./cmd/fleetlab        # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. The request names no model.

## Technical details

- **Steps:** assume a role, create a network endpoint, create a namespace, create a load balancer, deploy the runtime, run a smoke test. Six jobs run across three pods.
- **Recovery:** a reconciler notices a dead pod and starts a replacement that adopts its unfinished jobs. In durable mode, a step with no recorded result runs again with the same key.
- **Manual kill:** a pod dies after its next cloud call that succeeds. If it has no call left, nothing happens.
- **SLO:** the share of jobs that finish within 3 s, with a 95% target. Recovery time runs from the last kill to the end of the run.
- **Privacy:** the gateway receives instructions, the counts and run mode or the alert text and action list, and a visitor id taken from the forwarding header or your address.
- **Limits:** a new run is refused while 4 of the kept runs are going. The last 30 are kept. There is no sign-in.
- **Metrics:** `GET /metrics` gives totals over the kept runs in Prometheus text format.
- **Not included:** real Kubernetes, real cloud accounts and a stored journal.
