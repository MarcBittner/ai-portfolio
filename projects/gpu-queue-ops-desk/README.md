# GPU queue and fleet desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-queue-ops-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that shares a cluster of graphics cards (GPUs) has to decide whose job runs when,
what to do with a failing server, and what to build next. This app turns a request written
in plain words into job files, compares three schedulers and helps triage server logs.

**Live demo: [gpu-queue-ops-desk.demo.tanglement.ai](https://gpu-queue-ops-desk.demo.tanglement.ai)**

The cluster, the jobs and the logs are invented. Nothing is sent to a real cluster.

![A job request turned into a decision and job files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-queue-ops-desk/docs/main.webp)

## Try it

1. On **1. Ask for a job**, press **Submit request**. The request is accepted with a cost of $480, a Kubernetes Job, a Slurm script and the wait under each scheduler.
2. Press **research needs 12 GPUs for 4 hours**. It is refused, because a job on more than one server takes whole servers of 8 GPUs.
3. Open **3. Node triage** and press **Triage this log**. The log for gpu-07 is a lost GPU. Press **Approve**, then **Try: return to service now**. The move is refused.
4. Open **4. Roadmap** and press **Write the leadership update**.

## Screens

| Screen | What it does |
|---|---|
| Ask for a job | Reads a request, decides, writes the job files and simulates the wait |
| Queue and cost | One week of jobs and server failures under three schedulers, with waits, queue depth and the costliest jobs under backfill |
| Node triage | Twelve nodes, sample logs for six of them, a proposed action, approval and an audit log |
| Roadmap | Five projects simulated one at a time and ranked by money recovered per engineer-week |
| Eval | Scores for the rule path with its misses, and the log cases run on a live model |

## How the AI is kept honest

- **Code, not the model, decides whether a job is accepted.** The model only extracts fields. The limit: a number can land in the wrong field, and the urgent flag is not checked.
- **The model cannot move a node.** In triage it only names a category, and the proposal waits for a person to approve. The limit: there is no sign-in.
- **A rule that matches a log outranks the model.** The limit: the rules are keyword patterns. A log with the word OK and no fault pattern is called healthy.
- **In triage, a log that matches an instruction pattern is not sent to the model.** No action is proposed for it. The limit: the pattern list is short, and other wording gets through.
- **A node in repair is refused a jump straight back to service.** The server allows only listed state changes. The limit: from validating it can go to service, and no validation is run.

![Node triage with a proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-queue-ops-desk/docs/after.webp)

A model is used when `LLM_GATEWAY_URL` points at a gateway. Without it, rules and templates answer the request, triage and leadership update.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Intake rules]
  A --> S[Scheduler simulator]
  A --> N[Server states and triage]
  A --> E[Eval]
  A -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root.

```bash
cd projects/gpu-queue-ops-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gpuq.evals
uvicorn gpuq.api:app --port 8041
```

Then open http://127.0.0.1:8041.

## Technical details

- **Privacy:** node states are kept in server memory for up to 300 sessions, and a page reload starts a new one. With a gateway set, request text, log text, roadmap facts and the visitor's address or session id can be sent to it.
- **Simulator:** 168 hours on 12 nodes of 8 GPUs, with node failures and checkpoints. A job over 8 GPUs needs whole empty nodes.
- **Assumptions:** $2.50 per GPU-hour and the engineer-week estimates are assumed, not measured. Roadmap figures average five synthetic weeks.
- **Eval:** 11 intake and 13 log cases, some written to beat the rules, plus two instruction cases.
- **Not included:** real server management, a live Kubernetes or Slurm cluster, several GPU types, and stored state.
