# LLM pipeline reliability lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-pipeline-reliability-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A help desk wants a language model to turn free-text requests into tickets: a category, a priority
and the employee it is about. Models return broken or wrong answers, and sometimes do not answer.
This page shows the guards around the model, measures what they gain, and tests a prompt change
before it is let through.

**Live demo: [llm-pipeline-reliability-lab-demo.tanglement.ai](https://llm-pipeline-reliability-lab-demo.tanglement.ai)**

All requests and employees are invented.

![One request with its accepted ticket and the trace of model calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-pipeline-reliability-lab/docs/main.webp)

## Try it

1. Choose the third sample, which starts with "Please set up accounts". Set **Pipeline** to `naive` and press **Run**: the request is rejected, because the output is not valid JSON. Set it to `resilient` and press **Run**: the second attempt is accepted.
2. Tick **primary model is down** and press **Run**. The trace shows three timeouts, then an answer from the `fallback` model.
3. Press **Run all three, normal and with the primary down**. Compare **Valid tickets** and **Fully correct** for the three pipelines.
4. Under **Candidate prompt** choose `v3` and press **Run gate**. It is blocked, because requests about security are no longer recognised.
5. Press **Edit a copy**, add the line `security: phishing, suspicious, breach, malware, clicked a link, lost phone, stolen` and press **Run gate**. It passes.

## What it does

| Part of the page | What it does |
|---|---|
| Send one request through the pipeline | Runs one request and lists each model call, its result and its time |
| What the guards buy | Runs 24 labelled requests through three pipelines, on a normal day and in an outage |
| Change a prompt, run the gate | Compares a candidate prompt with `v1` and gives the reasons if it is blocked |
| Spot check on a live model | Sends the request to a real model if a gateway is set |

## How the AI is kept honest

- **An answer is checked before it becomes a ticket.** Code checks the category, the priority and that the employee is in the directory. It does not notice a wrong answer that looks valid, such as another real employee. The `naive` pipeline skips these checks to show the difference.
- **In `resilient`, a rejected answer is retried.** The next call to the same model carries a repair flag, but not the reason. The stand-in is written to halve its fault rate on that flag, so the gain is assumed. After three failed calls the `fallback` model gets two. If those fail too, there is no ticket.
- **An outage does not stop the tickets.** With the primary model down, `resilient` still gives 24 valid tickets of 24, but 67% are fully correct, against 96% normally: the `fallback` model is worse at priorities.
- **After three failed requests in a row, the primary model is skipped for four.** This cuts the calls per request in the outage test from 4.04 to 2.54. It works in the 24-request runs only, not when you send a single request.
- **A prompt change has to pass a gate.** It blocks low accuracy, a collapsed category, invalid tickets, slow answers and high cost. It knows only its 24 requests, and it runs on stand-in models.

![The gate blocking a prompt that lost the security category](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-pipeline-reliability-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Request text] --> P[pipeline.py]
  P --> M[Primary stand-in model]
  M --> C{Parse, check fields, find employee}
  C -->|ok| K[Ticket]
  C -->|rejected| M
  C -->|third failure| F[Fallback stand-in model]
  F --> C
  E[evals.py: 24 requests] --> P
  E --> G[Gate: pass or blocked]
  L[live.py: optional real model] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its script inside, no build step |
| Models | Two stand-ins in `model.py`; an optional real one behind a gateway |
| Data | Python files, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
plrl-gate v2
uvicorn plrl.api:app --port 8080
```

Then open http://localhost:8080. `plrl-gate v3` prints why that prompt is blocked and exits with 1.

## Technical details

- **Stand-in models:** they are plain code, not language models. Their faults depend on the request and the attempt, so a run repeats exactly. Both read their keywords from the prompt, so an edit can change the result. Times and costs are simulated.
- **Privacy:** nothing you type is stored. With `LLM_GATEWAY_URL` set, the spot check sends the text and the visitor's network address to that gateway.
- **Spot check:** its answer goes through the same checks and can be rejected. It is not part of the gate. Without a gateway the page says so. The request carries no key and no model name, so the gateway must supply both.
- **Limits:** a request can hold 600 characters and a prompt 3000. After **Edit a copy**, the gate uses the text box, not the menu, until you reload.
- **Tests:** they cover the checks, retries, the fallback, the gate, its exit codes and the page's API.
- **Not included:** sign-in, a ticket system, stored traces and automatic prompt rollout.
