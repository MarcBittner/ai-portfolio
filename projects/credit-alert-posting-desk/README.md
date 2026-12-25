# Credit alerts, posted once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://credit-alert-posting-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A credit and identity monitoring service hears from several credit bureaus, and they send
the same news more than once. This app turns one day of those reports into alerts, tries not
to tell anyone the same thing twice, and checks what it stored at the end.

**Live demo: [credit-alert-posting-desk-demo.tanglement.dev](https://credit-alert-posting-desk-demo.tanglement.dev)**

All consumers, lenders, bureaus and events are invented. No alert is delivered to anyone.

![The alert list, one row for each fact, with the bureaus that reported it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credit-alert-posting-desk/docs/main.webp)

## Try it

1. Press **Run the pipeline**. You see "8 alerts from 20 deliveries."
2. In the alert list, the Northwind Bank inquiry dated 2026-12-08 names three bureaus. Press **Draft message** on it. It appears below.
3. Press **Replay the whole feed**. The 20 deliveries are recognised as redeliveries and the alerts stay at 8.
4. Press **Crash, keyed posting**, then **Resume**: still 8 alerts and the checks pass. Press **Crash, naive posting**, then **Resume**: 9 alerts, and two checks fail.
5. Press **Write the on-call brief**, then **Run the eval**. After a naive crash the brief reports the run, and the eval reads "gate passes".

## What it does

The app is one page with five parts.

| Part | What it does |
|---|---|
| 1. Run the day's feed | Processes 20 deliveries and shows what happened to each one |
| 2. One fact, one alert, one message | Lists alerts with their bureaus and drafts a consumer message |
| 3. Break it | Replays the feed, or stops the processing mid-run and resumes it |
| 4. Reconciliation report | Counts by outcome and bureau, five checks, and a short on-call brief |
| 5. Offline eval | Compares results with expected outcomes written by hand |

## How the AI is kept honest

- **A retry finds the alert it already posted.** Code decides this: in keyed mode the alert id is a hash of the consumer, type, cleaned-up subject and reported date. The limit: reports that differ in date, or in a spelling the cleanup does not know, become two alerts.
- **The crash is placed where it hurts.** It comes after the alert is posted and before the event is acknowledged, so the naive mode, with a counter id, tells the consumer twice. The limit: it is a single fixed point in the sample feed.
- **The report reads what was stored.** It looks for unresolved events, double alerts and double notices, and, once no run is stopped midway, for alert sources that were not acknowledged. The limit: the first check, one outcome per delivery, tests little.
- **Code checks the model's draft.** A consumer message is turned down if a figure's whole-number part is not among its facts, if it holds another consumer's first name exactly as stored, or if it matches a short pattern of banned phrases. The limit: cents are not checked, and a reply that the gateway marks as offline skips these checks.
- **A missing model does not stop the run.** With no gateway set, or a plain web address for it that cannot be reached or returns an HTTP error, a template writes the text and says so. The limit: a mistyped address or a reply in an unexpected shape can still fail the request.

![A naive crash: the report fails two checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credit-alert-posting-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Bureau feed in code] --> P[Pipeline]
  P --> A[(Alerts, outbox, ack log in memory)]
  A --> R[Reconciliation checks]
  P --> U[FastAPI and one web page]
  R --> U
  M[Model gateway] --> C[Text checks]
  C --> U
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| State | In memory, one pipeline for each recent page session |
| Model | An optional gateway with a chat completions API, with template fallback |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and a Unix shell. From a clone of the repository:

```bash
cd projects/credit-alert-posting-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open port 8074 on your own machine, or the port set in `PORT`. The eval's exit code is the gate. Set `LLM_GATEWAY_URL` to use a model for the message and the brief.

## Technical details

- **Order of decisions for each delivery:** already acknowledged (redelivery), invalid (held with a reason), score change under 15 points (suppressed), same fact from another event (merged, its bureau added if new), else posted.
- **Eval:** it compares results with expected outcomes written by hand, and checks replay, both crash modes and sample messages.
- **Brief:** a simple word search judges whether a model draft says a check failed, and can be wrong either way. A reply that the gateway marks as offline skips this check.
- **Not included:** real bureau connections, a durable queue or database, sending of messages, and sign-in.
