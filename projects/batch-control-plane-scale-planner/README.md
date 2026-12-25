# Plan a job system's tenfold growth before it breaks

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform runs 100 million background jobs a day and expects far more within two years. This
demo shows what breaks first, which fix is safe, and whether a small team can finish it in time.

There is no live demo of this one. Run it on your own machine.

The platform, its capacities and its prices are invented assumptions. No real database or cloud account is used.

![Parts of the job system and the month each one saturates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/batch-control-plane-scale-planner/docs/main.webp)

## Try it

Start the app as shown under Run it and open http://127.0.0.1:8062 in a browser.

1. Read the first table. At 10x growth, job database storage saturates first, in month 1.
2. Press **Check proposal** on the ready-filled quick fix. Three changes are blocked, each with the safeguard it lacks.
3. Press the sample button for the full plan, then **Check proposal**, then **Sign off plan**. It is approved for design review.
4. Press **Find the plan**. It shows 48 engineer-weeks of changes and marks which land late. Set **Team size** to 3 and press it again.
5. Press **Draft memo**, then **Run the labelled proposals** to see the reader's score.

## What it does

| Part | What it does |
|---|---|
| What breaks if nothing changes | Use of each part today and after growth, and when it saturates within 24 months |
| Check a design proposal | Reads plain text into known changes, then checks safety and capacity |
| Cheapest safe plan, scheduled onto the team | Searches the combinations of changes and puts them in order |
| Decision memo and sign-off | A short memo, an approval or refusal, and a log |
| Evaluation | Scores the reader and the safety rules on labelled proposals |

## How the AI is kept honest

- **Code decides what is safe and what fits.** A risky change needs its safeguard in the same plan, and each part's rounded use is compared with a 70% limit. A model only reads proposals and words the memo. The limit: the order written in a proposal is not checked, and the capacities and prices are assumptions.
- **A safeguard named by the model alone is dropped.** It counts when the keyword rules also find it in your text. The limit: those rules are simple. "Idempotency keys are not needed" is counted as having them, and the Redis change then passes the safeguard check.
- **Sign-off refuses an unsafe or undersized plan.** The refusal and a reason go in the log. The limit: it does not read the original proposal text, and late changes do not block it.

![A risky proposal blocked, with the missing safeguards named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/batch-control-plane-scale-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Proposal reader]
  A --> C[Capacity model, safety rules, plan search]
  A --> W[Memo writer]
  R -. optional .-> M[Model gateway]
  W -. optional .-> M
  A --> S[(Sign-off log in memory)]
  C --> T[Infrastructure sketch]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| Model | Optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| State | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell that runs bash scripts.

```bash
cd projects/batch-control-plane-scale-planner
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Without `LLM_GATEWAY_URL` the keyword rules read proposals and the memo is a template.

## Technical details

- **Assumptions:** peak is 3x the daily average. One database primary takes 25,000 row writes and 8,000 claims a second and holds 24 TB. A worker pod runs 20 jobs a second.
- **Team time:** 60% goes to these changes, one change at a time.
- **Plan search:** it tries the combinations of changes, shard counts and scheduler counts. Among those that pass the safety rules and the 70% limit, it keeps the lowest sum of engineer time and a year of running cost.
- **Privacy:** with a gateway set and the model box ticked, proposal text, memo facts and the visitor's address are sent to it. There is no sign-in.
- **Data:** the sign-off log is in memory, up to 300 sessions of 50 entries, and a restart clears it.
- **Evaluation:** it measures the keyword rules, not the model. The proposals were written alongside the rules, so a pass guards against regressions only.
- **Sketch:** the cloud and Kubernetes text is for review and is never applied.
- **Tests:** pytest covers the model, the rules, the reader, the memo check and the API.
- **Not included:** real systems, load tests and durable storage.
