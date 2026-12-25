# SaaS connector sync desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://saas-connector-sync-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security product is only as good as its copy of a customer's settings. The services it copies
from limit requests, fail halfway and change their data without warning. This app shows a careless
client and a careful one pulling the same data, and what each one ends up with.

**Live demo: [saas-connector-sync-desk.demo.tanglement.ai](https://saas-connector-sync-desk.demo.tanglement.ai)**

The providers, files, users and apps are all invented.

![A failed sync under a rate limit, with its call-by-call timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-connector-sync-desk/docs/main.webp)

## Try it

1. Open **Run a sync**. Choose **Rate-limit storm** and the naive client, then press **Run sync**. It gives up with 62 percent of the files stored.
2. Switch to the resilient client and run again. One request is turned away, it waits as told, and all 120 files arrive with no duplicates.
3. Choose the scenario about a worker crash. The naive client writes 75 rows twice; the resilient one does not.
4. Run the naive storm once more, open **Troubleshoot** and press **Verify fix**. You see each cause, its owner and the result with the resilient client.
5. Open **Posture findings** and **Reliability goals** to see the risks in the last copy and how failed runs use up the error budget.

## Screens

| Screen | What it does |
|---|---|
| Connectors | Three invented providers with their rate limits, and six scenarios, five of them with faults |
| Run a sync | Result, coverage, duplicates, calls and a timeline; a button writes an engineer note |
| Posture findings | Risky settings in the stored copy, most severe first |
| Troubleshoot | Each cause with evidence, fix, owner and a proposed acceptance test |
| Reliability goals | Sync success and freshness against goals of 99 and 95 percent |

## How the AI is kept honest

- **Code decides the causes and the numbers.** Diagnoses, posture findings and goal figures are fixed rules. A model only writes the engineer note.
- **A note with an unknown figure is replaced.** A number of two or more digits that is not in the run's facts or the built-in note rejects the reply. Single digits and words are not checked.
- **A replayed page adds no duplicate rows.** The resilient client saves its place after storing a page and keeps one row per id and newer version.
- **A partial copy is labelled.** When fewer objects are stored than the source holds, the findings carry a partial view warning.

![Causes, owners and the result after verifying the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-connector-sync-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Sync engine]
  E --> P[Simulated providers]
  E --> R[Posture and diagnosis rules]
  A --> N[Note writer and number check]
  N -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML file |
| Data | Built in memory from fixed seeds |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8079.

## Technical details

- **Retries:** the resilient client retries 429 and 503 answers, up to 6 attempts per page, waiting the longer of the provider's asked delay and a growing random delay. It renews an expired token once per run.
- **Changed fields:** a page missing a required field is not retried; the run stops, and the resilient client keeps its place.
- **Time:** waits advance a counter instead of sleeping, so a run finishes at once and repeats the same way.
- **Reliability figures:** 240 earlier runs, 2 of them failed, are invented; runs you make on the page are added.
- **Not included:** real provider APIs, sign-in and stored history.
