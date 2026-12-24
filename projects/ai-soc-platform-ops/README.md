# AI SOC platform operations agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-soc-platform-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When the platform behind a security service starts failing, someone has to find the cause before
changing anything. This app investigates a sample page, shows the evidence, and waits for a person
to approve the fix.

**Live demo: [ai-soc-platform-ops.demo.tanglement.ai](https://ai-soc-platform-ops.demo.tanglement.ai)**

All telemetry, customers and clusters are invented. Fixes are simulated.

![The list of pages to investigate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-soc-platform-ops/docs/main.webp)

## Try it

1. Pick the first page, about failing investigations on gke-us-central1, keep Variant 0 and press **Investigate**. The verdict is a bad deploy, and cost per investigation reads 2.6 times its baseline. Click an evidence chip to see the data.
2. Press **Approve** on the proposed rollback. The page describes the simulated effect, and the audit trail records your decision.
3. Pick the second page and press **Investigate**. A log line telling the agent to shift traffic is blocked, and the proposal throttles the customer that is flooding the workers.
4. Pick the third page and press **Investigate**. A planned replay explains it, and the agent proposes nothing.
5. Open **Scorecard** to see how the agent does across the incident types, next to a rule that only reads the alert name.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Pick a page; see queries, cause scores, verdict, cost, runbook steps, actions and the audit trail |
| Scorecard | Results by incident type, evidence and audit checks, and a pass or fail gate |

## How the AI is kept honest

- **Code picks the cause and the action.** Six possible causes each have weighted checks over the gathered data. The model only writes the hand-off note. The limit: the checks were written for this simulator.
- **Changes wait for a person.** A rollback, traffic shift, config revert, throttle or alert change is a proposal until approved. The limit: a page to a human is sent without approval, and everything here is simulated.
- **Unsure means escalate.** When no cause scores 0.60, or the top two are less than 0.25 apart, the agent pages the incident commander instead of choosing.
- **Log text is treated as data.** Lines that match a few instruction patterns are left out of the checks. The limit: only log lines are scanned, and other wording gets through.
- **The model note is checked lightly.** A very long note is replaced by a note from rules, and so are some notes that name a made-up cluster. The limit: many wrong names and sentences pass.

![A verdict with cause scores and proposed actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-soc-platform-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulated incident data]
  A --> I[Agent: read tools and cause checks]
  I --> S
  I --> R[Runbook search]
  I --> P[Proposals, approval, audit log]
  A -.hand-off note.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Search | A small BM25 ranking written in the project |
| Data | Generated in code; runs held in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline scorecard |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
python -m socops.evaluate
pytest -q
uvicorn socops.api:app --port 8080
```

## Technical details

- **Incidents:** seven types, and the page offers three variants of each. The scorecard runs those offline.
- **What the scorecard shows:** the data comes from the same project, so it is a regression gate, not a claim about accuracy in the field.
- **Audit log:** each entry stores a hash of the one before it, and the page shows whether the chain verifies.
- **Runs:** only the latest 40 are kept, and they are lost on restart. There is no sign-in, so an approval carries no name.
- **Model:** the request carries no key and no model name. Without a gateway, rules write the note and the page says so.
- **Not included:** real clusters, real metrics, real commands. The commands shown are text only.
