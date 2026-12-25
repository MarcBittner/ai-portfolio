# Finding what broke when a legal AI agent fails

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legal-ai-api-agentic-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-000000?logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)

AI agents can fail quietly: a search tool times out halfway through a job, or an agent repeats one step and runs up the bill.
This app watches three legal AI agents, raises an alert, shows the evidence, and suggests a fix. Fixes that change the
model or the prompt wait for a person.

**Live demo: [legal-ai-api-agentic-ops.demo.tanglement.ai](https://legal-ai-api-agentic-ops.demo.tanglement.ai)**

All traffic and prices are invented, and each fix is simulated.

![An alert investigated, with evidence and a runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-ai-api-agentic-ops/docs/main.webp)

## Try it

1. **Legal research answers start failing** is selected. Two agents are alerting. Press **Investigate**. You see the failing search tool and its release, evidence rows, and a runbook.
2. Each evidence row has **open trace**, which shows one run step by step.
3. Pick **The bill jumps, nothing errors** and press **Investigate**. The drafting agent is looping, and the fix shows **Approve** and **Reject**.
4. Pick **A short burst of errors**. The page shows no alert.
5. Pick the first scenario again. Untick **always keep errors**, **always keep slow runs** and **always keep runs with many tool calls**, then drag the slider to 1%. Stored spans and cost fall, and **Alerts still firing** drops to 0 of 2.

## What it does

One page in five numbered sections and a log.

| Part | What it does |
|---|---|
| Traffic | Shows one hour of runs for three agents, before and after minute 30 |
| Investigate | For an alert, names a cause, lists evidence with a trace for each row, and proposes a runbook |
| Keep or drop | Shows what sampling does to cost, estimates and alerts |
| Instrumentation | A short code sample of how a run is traced |
| Rule score | Replays seeded hours and counts correct diagnoses |
| Runbook log | Records runbook actions |

## How the AI is kept honest

- **Code decides first, the model gives a second reading.** Alerts, cause and runbook come from plain rules. The model sees the alerts and evidence rows. Its reply can stop an automatic run, but cannot start one the rules would not.
- **A reply is checked before it counts.** The check looks for a cause label and an evidence number. Whether the text matches the evidence is not checked.
- **A disagreeing model hands the choice to a person.** This applies to an accepted reply that names another cause. If no model is set, the rules alone decide.
- **Model and prompt changes wait.** The prompt and route runbooks show as waiting. All steps are simulated, and there is no sign-in.

![A looping agent with its runbook waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-ai-api-agentic-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Seeded fleet of 3 agents] -->|OpenTelemetry spans| A[Alerts and diagnosis rules]
  A --> M[Model gateway, optional]
  M --> C[Reply check]
  A --> R[Runbook plan]
  C --> R
  R --> W[FastAPI and one web page]
  F --> S[Tail sampling]
  S --> W
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, one static HTML page |
| Tracing | OpenTelemetry SDK, with spans held in memory |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, optional |
| Tests | pytest, plus a replay in `evaluate.py` |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m agentspans.evaluate
uvicorn agentspans.api:app --app-dir src --port 8080
```

Then open port 8080. Without `LLM_GATEWAY_URL` the page shows the rules' diagnosis and says so.

## Technical details

- **Alerts:** failed runs that burn a 98% success target too fast, or cost per run at least doubled. Where neither fired, a 95th percentile run time at least doubled.
- **Sampling:** the keep rules hold runs with an error, runs over 5 seconds and runs with more than 5 tool calls.
- **Cost figures:** they assume 2 billion spans a day at $0.30 per million. Token prices are illustrative.
- **Rule score:** 48 seeded hours, 12 per case, the faulty ones at four strengths, all diagnosed correctly. The rules were written against the same generator, so this catches changes and does not measure real traffic. It does not score the model.
- **Log:** kept in memory, holds the last 100 entries, shows the last 8, and is shared by all visitors.
- **Not included:** no trace collector or store, no real remediation and no sign-in.
