# Event Step Worker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-step-worker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A support team wants software to read a ticket, draft a reply and send it. If the program dies
halfway, the customer should not get two emails or none. This small service saves each finished
step, so a new worker picks up where the dead one stopped.

**Live demo: [event-step-worker-demo.tanglement.dev](https://event-step-worker-demo.tanglement.dev)**

The tickets are invented, and no email is sent: it is a record inside the service.

![A run whose worker was killed, with its journal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-step-worker/docs/main.webp)

## Try it

1. Press **Run, and kill the worker after the email leaves**. The worker process kills itself. The journal shows the run requeued, two finished steps replayed and the second send blocked.
2. When the run is done, press **2. Ask the model what happened**. You see the verdict worked out by code, with journal line numbers, and the model's answer if one is reachable.
3. Press **Model step fails twice** to see two waits and then success. Press **Bad recipient (no retry)** to see the run fail.
4. Press **Compare FIFO with fair scheduling** and compare the quiet tenant's longest wait.
5. Press **Run the eval** to see seven case results, some from killed worker processes. A second press within a minute shows the stored result.

## What it does

| Part | What it does |
|---|---|
| Send an event | Starts a run, with a chosen failure, or delivers one event twice |
| Run journal | Lists the run's events, and the label and draft with where each came from |
| One tenant floods the queue | Queues 16 jobs from one tenant and 3 from another, with both schedulers |
| Check the guarantees | Shows the eval, run without a model, with PASS or FAIL for each case |

## How the AI is kept honest

- **A finished step is served from the journal instead of running again.** The limit: the step in flight when a worker dies runs again, including its model call.
- **A repeated send from one run is blocked by a key made of run and step.** The keys live in the executor's memory. A restart of the executor forgets them, along with the runs.
- **The model's diagnosis is checked against one made by code.** The reply is searched for verdict names as plain text, so "unhealthy" counts as "healthy". The first one found must match, and each line cited as #number must exist. It does not check the sentence itself, and a line written without # is not looked at.
- **An unusable label or draft is replaced and marked.** The classifier's reply is searched for four labels, and unless exactly one appears a keyword rule decides. Letters are enough: "another" counts as "other". If the model gives no draft, a template is used. The wording of a model's draft is not checked, so it can promise a refund.

![The journal after recovery, with the replay and the blocked second send](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-step-worker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> E[Executor: queue, journal, scheduler]
  E <-->|JSON lines over pipes| W[Worker process: workflow code]
  E --> J[(Journal file in the temp folder)]
  W -->|optional| G[Chat completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Go 1.22, standard library only |
| Workers | A child process of the same program, talking over stdin and stdout |
| Model | An optional gateway at `LLM_GATEWAY_URL` with a chat completions endpoint |
| Page | One HTML file with inline script, embedded in the binary |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later, and a C compiler for the race test. No database and no model are required.

```bash
go test -race ./...
go run ./cmd/stepworker eval
go run ./cmd/stepworker
```

Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. The requests carry no API key and no model name.

## Technical details

- **Retries:** a retryable failure gets up to 4 attempts, waiting 400 ms and then doubling. A worker death does not use up one of the 4 attempts. A worker that hangs is not detected.
- **Scheduling:** 4 slots, at most 2 per tenant under fair scheduling. The page's own tickets share one tenant.
- **Journal:** kept in memory, so runs do not survive an executor restart.
- **Privacy:** run ids are sequential, and there is no sign-in, so a visitor can read another run's ticket text. With a gateway set, the ticket text and the visitor's address are sent to it.
- **Limits:** live runs share one worker process, while the eval and the burst test start their own. Ticket text is capped at 400 bytes. Above 300 runs, the executor drops finished ones from the oldest end, and stops at an unfinished one.
- **Tests:** delivery cases with real killed processes, a kill from outside, fair scheduling, the label parser and the diagnosis check.
