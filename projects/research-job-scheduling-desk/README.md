# GPU job scheduling desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-job-scheduling-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Research and trading teams share one pool of graphics processors, and a platform team decides
who runs when. This app takes a job request in plain words, compares ways of queueing it,
handles a failing server, and ranks what to build next.

**Live demo: [research-job-scheduling-desk.demo.tanglement.ai](https://research-job-scheduling-desk.demo.tanglement.ai)**

The cluster, jobs and logs are invented.

![The job request screen with a request and its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-job-scheduling-desk/docs/main.webp)

## Try it

1. Press **Submit request** with the sentence already filled in. Read correctly, it is accepted at a compute cost of $480, with a Kubernetes Job, a Slurm script and the wait under each scheduler. Fair share makes this research job wait longest.
2. Press `research needs some GPUs for the backtest` to be asked for what is missing.
3. Open **Node triage** and press **Triage this log** for gpu-07. Press **Approve**: the server goes to repair. **Try: return to service now** is then refused.
4. Click gpu-02, whose log gives orders to the model, and press **Triage this log**. The proposal is blocked, with no Approve button.
5. Open **Roadmap**. Fair share shows a negative gain. Press **Write the leadership update**.

## Screens

| Screen | What it does |
|---|---|
| Ask for a job | A sentence in, a decision out; an accepted one gets cost, waits and two job files |
| Queue and cost | One invented week under three schedulers: use, waits, queue depth, and the eight dearest jobs under backfill |
| Node triage | Server states, a log to classify, a proposal to approve and an audit log |
| Roadmap | Five projects, each simulated alone and ranked by recovered money per engineer-week |
| Eval | Scores for the rule path with its misses, and a run of the log cases on the model |

## How the AI is kept honest

- **A GPU or hour count from the model is matched against numbers in your words.** A number also counts times 8 when the text contains "node", and times 24 when it contains "day", even inside "today". The phrases "overnight" and "a day" add hours too. A reply that swaps GPUs and hours passes, and the urgent flag is not checked.
- **A rule match beats the model.** The model decides only a log that no rule recognises, and it can call such a log healthy. The healthy rule matches the word "ok", so it can be wrong too.
- **A log that gives orders is not sent to the model.** A short list of patterns catches it and nothing is proposed. Orders worded another way get through; the model can still only name a category.
- **Triage waits for Approve before changing a server.** Repair cannot jump straight to in service. A direct API call can still make any allowed state change without approval, and no validation test is run.
- **The leadership update is checked for digits not in the facts, and for the first project's name.** A reply that fails is replaced by a template. Numbers in words and the reasoning are not checked.

![A server log classified, with the proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-job-scheduling-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Request check] --> S[Scheduler simulator]
  A --> N[Server states and approval]
  A --> R[Roadmap ranking] --> S
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Simulator | Plain Python with fixed random seeds |
| AI | An external model gateway, with rules and templates as fallback |
| Tests | pytest, and a labelled eval |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m gpuq.evals
uvicorn gpuq.api:app --port 8041
```

Then open the address Uvicorn prints. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Fallback:** if `LLM_GATEWAY_URL` is unset, or the gateway refuses the connection, the request, triage and update use rules and templates. The eval's model run then shows no answer.
- **What leaves the server:** with a gateway set, request text, server logs and roadmap facts are sent to it, with the visitor's forwarded address or page id.
- **Simulator:** 168 hours on 12 nodes of 8 GPUs, with node failures and restarts from a checkpoint. Jobs of up to 8 GPUs sit on one node; larger jobs need whole empty nodes. Fair share orders by priority, then by GPU-hours booked to each team when its jobs start.
- **Assumptions:** $2.5 per GPU-hour and fixed engineer-week estimates per project. Roadmap figures are means over five seeds.
- **Limits:** the extracted counts must be 1 to 64 GPUs, a multiple of 8 above 8, and at most 72 hours. Extraction can misread numbers written with commas.
- **State:** server states are in memory per page load. The 300 most recently used are kept.
- **Not included:** a real cluster, real hardware management, several GPU types, sign-in and saved state. Job files are not submitted.
