# AI-SOC investigation board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-soc-investigation-board-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team that lets software investigate alerts has to know what it closes wrongly, how fast
it is and what each case costs. This app has a sample alert queue, a simulated speed drill and a
cost estimate, and lets a person record a different verdict.

**Live demo: [ai-soc-investigation-board-demo.tanglement.ai](https://ai-soc-investigation-board-demo.tanglement.ai)**

All alerts, prices and timings are invented.

![Alert queue with verdicts and the evaluation table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-soc-investigation-board/docs/main.webp)

## Try it

1. On **1 · Investigate**, click a row titled "Valid session token replayed from a new network". The tools find nothing, so it reads benign with low confidence and goes to an analyst.
2. Press **Ask the model for a second opinion**, type a name in the analyst box and press **Confirm threat**.
3. Drag **Review threshold** down to 0.40. The evaluation table shows three threats closed wrongly at that level, and none at 0.60.
4. Open **2 · Production readiness**. Pick "Model provider is slow" and press **Run**, then try "Add investigation workers", then "Fail over to the small model". Only the last one recovers.
5. Open **3 · Cost per investigation**, untick "route easy alerts to the small model" and press **Update**.

## Screens

| Screen | What it does |
|---|---|
| 1 · Investigate | The queue, the steps for one alert, an analyst sign-off and the threshold table |
| 2 · Production readiness | A simulated incident drill and a readiness gate |
| 3 · Cost per investigation | Cost of one case, of a month, and what routing saves |

## How the AI is kept honest

- **Code gives the verdict.** A weighted score over fixed tool results decides malicious or benign. The model only gives a second reading. The limit: a disagreement is shown in a note, and the queue does not move the alert.
- **The evaluation can fail.** Each label comes from the scenario that made the alert, and one kind of incident has no visible signal. The limit: the same data set defines both the signals and the labels.
- **A sign-off needs a name.** A determination with an empty name is refused. The limit: there is no login, so the name is not checked.
- **The gate shows its parts.** Missed threats, mitigations, runbooks and cost are computed from the current data. The limit: the checks for the objective, the burn alerts and analyst feedback are fixed as passing.

![The evaluation table and readiness results after the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-soc-investigation-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Agent: six tool reads and a score]
  A --> E[Evaluation over labelled alerts]
  A --> R[Drill, gate and cost model]
  A --> L[(Analyst log in memory)]
  A -.second reading.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Alerts built in code; analyst log in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a browser walk script |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn socboard.api:app --port 8080
```

## Technical details

- **Alerts:** 33 alerts from 11 kinds of incident, three of each, most of them alike.
- **Score:** signals add or subtract points, and a score of 1.5 or more is malicious. Confidence is the distance from that line, scaled to at most 1.
- **Drill:** the objective is 95% of investigations within 120 seconds. Burn alerts page at 14.4 times and ticket at 6 times. Stage times are fixed with a repeatable spread, so this is a model, not a benchmark. No infrastructure is changed.
- **Cost:** token prices, worker time and query cost are assumptions written in `cost.py`.
- **Analyst log:** the last 200 determinations, shared by all visitors and lost on restart. Overrides among the stored ones are counted and are not fed into the evaluation, although the page says they become evaluation cases.
- **Model:** the request carries no key and no model name. Without a gateway the page says no model answered.
- **Not included:** real alert sources, sign-in and saved data.
