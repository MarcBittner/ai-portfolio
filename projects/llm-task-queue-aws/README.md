# A job queue for slow AI model calls

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-task-queue-aws.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that sends long requests to an AI model gets bursts, retries and failures. This app takes
jobs through an API, simulates how a queue copes under load, and writes a cloud setup with a rough
monthly cost.

**Live demo: [llm-task-queue-aws.demo.tanglement.ai](https://llm-task-queue-aws.demo.tanglement.ai)**

The jobs are invented, the model answers are simulated, and no cloud resources are created.

![A simulation run with its results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-task-queue-aws/docs/main.webp)

## Try it

1. Press **Submit job (Idempotency-Key: demo-1)**, then **Submit the same request again**. The second reply carries the same job id, marked as replayed.
2. Press **Send 8 rapid requests**. Once the limit is used up, requests are told to wait.
3. Press **Run simulation**. With the values filled in, you see 3 duplicate executions, 6 jobs in the dead-letter queue and none lost.
4. Press **Sweep visibility timeout**. The duplicates reach zero at the longer timeouts.
5. Press **Generate and lint plan**, then **Generate a sloppy plan**. Seven checks pass, then all seven fail.

## What it does

| Part | What it does |
|---|---|
| Job API | Takes a job, returns its status, and replays a repeated key |
| Rate limit | A burst of 5, then 1 per second for new jobs of each tenant name |
| Simulation | Runs the queue in virtual time with failures and jobs that keep failing |
| Cloud plan | Writes infrastructure files, checks them and estimates a monthly cost |

## Why it is built this way

- **A redelivered job applies its effect at most once.** In the simulation, results are keyed on the job id. The limit: the duplicate work is still done.
- **Retries stop.** When a job comes up again after the set number of deliveries, it moves to the dead-letter queue. The limit: the live worker does not fail jobs, so you see this in the simulation.
- **The simulation uses the live queue code.** A fixed seed repeats a run exactly. The limit: job times are drawn from a formula, not measured.

![The plan checks for a sloppy setup](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-task-queue-aws/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  API --> Q[Queue in memory]
  Q --> W[Background worker]
  W --> F[Fake model answer]
  API --> S[Load simulation]
  S --> Q2[Same queue code]
  API --> T[Infrastructure writer and checks]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Queue | Written here, in memory, in the style of a cloud queue service |
| Page | One HTML file with its own script |
| Cloud plan | infrastructure code for containers, queue, database, file storage, content delivery, access rules and network |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn llmqueue.api:app --port 8080
```

## Technical details

- **Queue.** A received job is hidden for the visibility timeout and shows again if it was not deleted, until it reaches the delivery limit.
- **Checks.** They search the generated text for set patterns. They are not a policy engine, and the files are not applied.
- **Plan cost.** Approximate list prices for containers, database and network gateways. It is not a quote and leaves out data transfer, storage and request charges.
- **Privacy.** No sign-in. Anyone with a job id can read that job, prompt included, and ids are numbered in order.
- **State.** Jobs, keys and limits clear on restart.
- **Tests.** Run `pytest` for the API, the queue, the simulation and the plan checks.
- **Not included.** A real model, a message broker and a stored database.
