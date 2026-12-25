# Security Alert Tuning Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://secops-detection-tuning-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team writes alerts to catch attackers, and many also fire on ordinary work. This
app drafts an alert, replays a day of logs against it, shows how often it was right, tunes
it and asks for approval before a trial run.

**Live demo: [secops-detection-tuning-desk-demo.tanglement.dev](https://secops-detection-tuning-desk-demo.tanglement.dev)**

All accounts, addresses, events and records are invented.

![Backtest of a first-draft rule with attacks and look-alikes labelled](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-detection-tuning-desk/docs/main.webp)

## Try it

1. The page opens on the credential stuffing threat with a rule drafted. Press **Backtest**. Precision is 0.385, with 8 ordinary look-alikes among the alerts.
2. Press **Triage** on an alert to see a priority and three response steps.
3. Press **Tune**. It requires 20 distinct accounts, and precision on a second day goes from 0.429 to 0.75.
4. Press **Propose shadow deploy**, then **Approve**, then **Run shadow deploy**.
5. In "Load a bad rule..." choose the "Too noisy" rule, then propose, approve and run it. It raises 350 alerts and is switched off.

## Screens

| Screen | What it does |
|---|---|
| Workbench | Draft, edit, backtest, triage, tune and propose a rule |
| Coverage | The six threats, with second-day scores after a trial run |
| Eval | Tunes each threat's template on one day and scores it on another, three times |
| Audit and ops | A log of proposals, approvals and shutoffs, with counters |

## How the AI is kept honest

- **A model's rule is data that code checks before it runs.** Field names and operators come from fixed lists. The check covers the shape of a rule, not whether it is a good one.
- **A model draft has to catch something first.** A draft that finds no planted incident on the first day, or raises over 25 alerts, is replaced by a template. This is measured on invented logs only.
- **A filter or grouping on the answer key is refused.** The same goes for request content. The key exists because the attacks were planted.
- **A summary with an unexpected figure is set aside.** The template is shown as the answer, with the model's text under it. Only the digits are compared, not their units, so a wrong sentence can pass.
- **A trial run needs an approval first.** Anyone using the page can give it, and a trial only records. The response steps are text, and nothing is blocked.

![A rule before and after tuning on a second day of logs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-detection-tuning-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Threat] --> D[Draft: model or template]
  D --> V[Check the rule]
  V --> S[(SQLite copy of a day of logs)]
  S --> B[Score against answer key]
  B --> U[Tune, score a second day]
  U --> P[Propose and approve]
  P --> H[Trial run or shutoff]
  S --> R[Alert facts and response steps]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Page | One static HTML file |
| Model | A gateway set with `LLM_GATEWAY_URL`; templates without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/secops-detection-tuning-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                     # about a minute
python -m detlab.evaluate     # exits 1 if the gate fails
uvicorn detlab.api:app        # http://127.0.0.1:8000
```

## Technical details

- **Data:** about 4,800 events a day, built from a seed, with attacks on six threats planted among ordinary look-alikes.
- **Tuning:** a step-by-step search that can exclude a network type or role, require distinct values or a byte total, widen the window or raise the count.
- **Eval:** with templates, mean precision goes from 0.442 to 0.983 and recall stays 0.947. The logs and rules have one author, so this says nothing about attacks nobody planned for.
- **State:** proposals and the audit log are kept in memory and shared by all visitors.
- **Not included:** links between log sources, a real security log system, live containment or sign-in.
