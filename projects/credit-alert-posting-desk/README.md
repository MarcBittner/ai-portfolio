# Credit alerts, posted once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://credit-alert-posting-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A credit and identity monitoring product hears from several credit bureaus, and they send
the same news more than once. This app turns one day of those reports into alerts for
consumers, tries not to tell anyone the same thing twice, and checks its own work at the end.

**Live demo: [credit-alert-posting-desk-demo.tanglement.dev](https://credit-alert-posting-desk-demo.tanglement.dev)**

All consumers, lenders, bureaus and events are invented. Nothing real is read or sent.

![The alert list, one row for each fact, with the bureaus that reported it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credit-alert-posting-desk/docs/alerts.webp)

## Try it

1. Press **Run the pipeline**. You see "8 alerts from 20 deliveries." The **Why** column explains each merged, retried, suppressed and held row.
2. In the alert list, the Northwind Bank inquiry dated 2026-12-08 names all three bureaus. Press **Draft message** on it. The message appears below, with a label when a fallback wrote it.
3. Press **Replay the whole feed**. All 20 deliveries are recognised as redeliveries and the alerts stay at 8.
4. Press **Crash, keyed posting**, then **Resume**: still 8 alerts and the checks pass. Press **Crash, naive posting**, then **Resume**: 9 alerts, and the report fails "one alert per fact" and "one notice per fact".
5. Press **Write the on-call brief**, then **Run the eval**. The brief names the failed checks and the eval reads "gate passes".

## Screens

The app is one page with five parts.

| Part | What it does |
|---|---|
| 1. Run the day's feed | Processes 20 deliveries and shows what happened to each one |
| 2. One fact, one alert, one message | Lists alerts with their bureaus and drafts a consumer message |
| 3. Break it | Replays the feed, or stops the process mid-run and resumes it |
| 4. Reconciliation report | Counts by outcome and bureau, five checks, and a short on-call brief |
| 5. Offline eval | Compares results with expected outcomes written by hand |

## Why it is built this way

- **A retry finds the alert it already posted.** With keyed posting the alert id is a hash of the consumer, alert type, cleaned-up subject and reported date. The limit: two reports that differ in date, or in a spelling the cleanup does not know, become two alerts.
- **The crash is placed where it hurts.** It happens after the alert is posted and before the event is acknowledged. The naive mode uses a counter id and remembers duplicates too late, so the consumer is told twice.
- **The report reads what was stored.** Its checks look at the alerts and the outgoing messages, not at counters the pipeline kept about itself. It covers this one run in memory.
- **Code checks the words the model writes.** A consumer message is rejected if it states a number it was not given, names another consumer, or uses a banned phrase about fraud or account actions. The banned list is fixed, so other wording can pass, and numbers spelled as words are not checked.
- **A missing model does not stop the run.** If the model call fails or the draft is rejected, a fixed template is shown and labelled as such.

![A naive crash: the report fails two checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credit-alert-posting-desk/docs/report.webp)

## Architecture

```mermaid
flowchart LR
  F[Bureau feed] --> P[Pipeline]
  P --> A[(Alerts, outbox, ack log in memory)]
  A --> R[Reconciliation checks]
  P --> U[FastAPI and one web page]
  R --> U
  A --> W[Text checks]
  M[Model gateway] --> W --> U
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Uvicorn |
| Page | One static HTML page with plain JavaScript |
| State | In memory, one pipeline for each page session, up to 50 |
| Model | An optional OpenAI-style gateway, with template fallback |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/credit-alert-posting-desk
./run.sh setup
./run.sh test
./run.sh eval     # prints the eval result, the exit code is the gate
./run.sh serve    # http://127.0.0.1:8074
```

Set `LLM_GATEWAY_URL` to use a model for the message and the brief. Without it, templates are used and the page says so.

## Technical details

- **Order of decisions for each delivery:** already acknowledged (redelivery), invalid (held with a reason), score change under 15 points (suppressed), fact already posted (merged, bureau added), else posted.
- **Deploy:** one container, port from `$PORT`, `GET /health`, no database. A restart clears the state.
- **Eval:** `evaluate.py` compares against `truth.py`, written by hand, which the pipeline code does not import. It covers the dispositions, the three-bureau merge, replay, both crash modes, four bad messages and one good one.
- **Tests:** name cleanup, held reasons, counts, merge, replay and crash in both modes, the text checks, the API flow, session isolation and the gateway tiers.
- **Not included:** real bureau connections, a durable queue or database, sending of messages, and sign-in.
