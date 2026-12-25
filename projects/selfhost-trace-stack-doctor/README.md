# Self-hosted trace stack doctor

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/selfhost-trace-stack-doctor)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that run their own tool for tracing AI calls can lose data when it is set up
badly. This app reads a sample setup, lists what is unsafe, writes a fixed file
and estimates what ten times the traffic would need.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/selfhost-trace-stack-doctor)**

The deployments and log lines are invented. Run it on your own machine to try it.

![Audit findings for a broken sample deployment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfhost-trace-stack-doctor/docs/main.webp)

## Try it

1. Start the app (see Run it) and press **1. Healthy node: nothing to fix**. The audit has no findings and the patched file is marked ready.
2. Press **2. Events vanishing: audit, patch, triage**. You see findings such as evictable queue keys, public database ports and weak secrets. In the log table two causes are confirmed and one is not, with a query to run.
3. In the patched file, change `noeviction` to `allkeys-lru` and press **Validate this text**. The status changes to not-ready.
4. Press **3. Ten times next quarter: capacity and alerts**. The model needs 13 workers at today's peak and 6 are running. Below are alert JSON and autoscaling Terraform.
5. Under Write it up, press **Write**. With no model set up, the label says a fixed template wrote it.

## What it does

| Part of the page | What it does |
|---|---|
| Audit findings | Checks the compose file and gives a severity and a fix for each finding |
| Log triage | Matches log lines to known causes and marks which the config or capacity model backs |
| Patched compose file | Rewrites the file, audits it again and lets you edit and re-check it |
| Capacity plan | Estimates workers, storage and monthly cost for today and ten times |
| Alert and autoscaling files | Produces burn-rate and queue alerts and a Terraform scaling policy |
| Write it up | Drafts a reply to the user or a summary for the on-call lead |

## Why it is built this way

- **Code decides and the model only writes.** Findings, the patched file, the status and capacity come from plain functions. Limit: the rules are a short fixed list and will miss other problems.
- **A log line is treated as a guess until something backs it.** A cause is confirmed when a matching finding, or the capacity model, agrees. Limit: only a handful of log signatures are recognised.
- **The patch is audited as text.** The fixed file is written out, read back and checked with the same rules. Limit: passing means these rules are satisfied, not that the stack works.
- **A model reply gets a digit check.** If it has a run of digits found nowhere in the computed facts, or is over 600 characters, a template is shown and labelled. Limit: a new number built from known runs, such as a decimal, can pass, and so can wrong words.

![Capacity plan with ten times the traffic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfhost-trace-stack-doctor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Compose file] --> A[Audit rules]
  A --> P[Patch]
  P --> A
  L[Logs] --> T[Triage]
  A --> T
  V[Traffic profile] --> K[Capacity model]
  K --> T
  K --> F[Alert and autoscaling files]
  T --> W[Reply text: model or template]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Parsing | PyYAML |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/selfhost-trace-stack-doctor
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn stackdoctor.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** the three deployments, their logs and their traffic profiles are invented and built into the code. You cannot paste your own logs.
- **Your own compose file:** the validate call accepts other compose text up to a size limit. Malformed service entries can return a server error.
- **Capacity:** the plan states its assumptions beside the table. Unit prices are illustrative, not a quote.
- **Alerts:** the files are text to review. The app does not send them to any monitoring service or apply the Terraform.
- **Privacy:** with a gateway set, the computed facts and a visitor address are sent to it. Nothing you edit is stored by the app.
- **Tests:** they cover the audit, the patch, triage, capacity, the API and the reply checks, without calling a model.
