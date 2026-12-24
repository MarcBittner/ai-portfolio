# GRC Engagement Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grc-engagement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A compliance manager looks after several client companies at once, and each has an audit date. This
app shows which client will miss its date, what proof is missing, which analyst carries the work,
and what to tell the client.

**Live demo: [grc-engagement-desk-demo.tanglement.dev](https://grc-engagement-desk-demo.tanglement.dev)**

All clients, analysts and check results are invented.

![The client portfolio with status and open gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grc-engagement-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then click the client whose engagement reads "SOC 2 Type 2 + HIPAA". It is marked **will miss**, and a table lists its failed, missing and out-of-date controls first.
2. Under **Assigned analyst**, pick the analyst with 15 days queued. The client changes to **at risk**, since that analyst has less work in front of it.
3. Click the client whose engagement reads "SOC 2 Type 1" on AWS, then press **Sign off audit readiness**. It is refused, and the two open controls are named.
4. Press **Draft client update**. The same two gaps appear as business risks in a short message.
5. Press **Record fix and re-collect** on both rows, then **Sign off audit readiness** again. The client is marked **signed off**.

## What it does

| Part | What it does |
|---|---|
| Client portfolio | Audit date, forecast date, status and open gaps for six clients, worst first |
| Controls | Each control with its clauses, its evidence and how long that evidence stays fresh |
| Escalation | An open issue raised by the client, with the days it has been open and a button to close it |
| Draft client update | A short message about the date, the top gaps and what is needed from the client |
| Analyst pod | Clients, open gaps, queued fix work and weekly capacity per analyst |

## Why it is built this way

- **One control counts for several frameworks.** Each control is mapped once to its clauses, so one recorded fix raises the readiness of each framework the client needs. Limit: two of the 14 controls do not map to all four frameworks, and the mapping is a sample, not audit advice.
- **Missing or old proof counts as a gap.** A control is open if its check failed, was not run, or is older than its freshness limit. Limit: **Record fix and re-collect** marks the check as passed without asking for proof.
- **Sign-off is refused while a gap is open.** The server checks this and names the open controls, so skipping the page does not help. Limit: once given, a sign-off is not taken back if proof goes out of date later.
- **The forecast is a queue for each analyst.** Clients are cleared in order of audit date, so one overloaded analyst makes a specific client late. Limit: the days per fix and the fix days per week are fixed sample values.

![A client's controls with their clauses and state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grc-engagement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: gaps, forecast, client update]
  R --> L[Control library: clauses, freshness, fix days]
  A --> S[(Clients and evidence in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Rules | Plain Python in `rules.py`, with the control list in `library.py` |
| Data | Sample clients in memory, no database |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/grc-engagement-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn engagementdesk.api:app --port 8080
```

## Technical details

- **Frameworks:** SOC 2, ISO 27001, HIPAA and PCI DSS. A client is tested on the controls its own frameworks ask for.
- **Status:** a client will miss its date when the forecast lands after the audit. It is at risk when open work leaves less than 14 days to spare.
- **No model:** status, dates and the client message come from fixed rules and text templates.
- **Data:** audit dates are offsets from today, so the sample stays current. The evidence is written into `sample.py`; no cloud account is read.
- **Privacy:** there is no sign-in. All visitors share the same data in memory, and a restart or **Reset sample data** restores it.
- **Tests:** the kinds of gap, framework scoping, the analyst queue, the client message, the refused sign-off and unknown ids.
- **Not included:** links to compliance or cloud tools, sending the message, saved data, and the period of evidence a Type 2 audit looks back on.
