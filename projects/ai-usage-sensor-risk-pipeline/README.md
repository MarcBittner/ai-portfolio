# AI Usage Sensor Pipeline

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Staff use AI tools the security team has not listed. This app takes reports of that use, lists the
AI tools seen at each company, scores the risk and answers allow, coach, block or review.

This demo has no live address now. Run it with the commands below.

All companies, apps, users and events are invented.

![The main screen of the app](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-usage-sensor-risk-pipeline/docs/main.webp)

## Try it

1. Press **1. A clean prompt to an approved app**. The event is allowed at risk 0, and each pipeline stage shows its time.
2. Press **2. A credential pasted into an unapproved tool**. It is blocked at risk 100. The stored payload shows "[AWS_ACCESS_KEY]" in place of the key.
3. Press **3. The same paste under the other tenant's policy**. The strict tenant blocks it. The other tenant approves that tool, so it only coaches, at risk 70.
4. Press **4. An AI app nobody listed**. The path, request fields and page title mark it as AI, and it is coached as an unlisted app.
5. Press **6. Replay all 14 events: inventory**, then **7. Eval**. You see the list of AI apps for each tenant, then a table that sets the pipeline against a check of known hosts and programs only.

## What it does

| Part | What it does |
|---|---|
| One sensor event | A form to edit and send one event, ask for a coaching note, or reset both tenants |
| Tenants: inventory and risk picture | Apps seen at each tenant, with users, events, highest risk and approval |
| Eval and throughput | Scores the pipeline on labelled events and times a batch run |

## How the AI is kept honest

- **Known apps and clear traffic need no model.** A list of hosts and desktop programs is checked first. Then points are added for the request path, the request fields and the page or host name. To judge traffic, a model is asked only about the unclear middle, and that event waits for the answer. The list and points are hand written and small.
- **The model picks from a fixed set.** For traffic, its reply is read as JSON saying AI or not, with one of five categories when it says AI. Text that fails to parse, or an AI answer with another category, sends the event to review. A reply that passes is trusted, so it can be wrong. A badly formed response from the gateway itself can fail the request.
- **Score and decision are plain code.** For traffic judged AI, points are added for an unlisted or unapproved app, for sensitive findings, and 10 more when such data is pasted or uploaded. The total is capped at 100 and compared with the tenant's two thresholds. Traffic still unclear after that goes to review. The limit: traffic judged not AI scores 0, even with a key in it.
- **Coaching wording is checked before it is shown.** A model note is dropped for the scripted text if it is under 5 or over 45 words, begins with "Hi ", "Dear " or "Hello", contains "regards" or an opening square bracket, or repeats the first 12 characters of the payload. It can still quote a later part.

![The app after some of the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-usage-sensor-risk-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> N[normalize: find and redact] --> C[classify] --> S[score] --> D[decide] --> T[record per tenant]
  C -->|unclear traffic only| M[Model gateway, optional]
  A -->|coaching note| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page |
| Data | In memory, no database |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and a scored eval command |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-usage-sensor-risk-pipeline
./run.sh setup
./run.sh test
./run.sh eval      # exits 0 when the pipeline passes and the baseline fails
./run.sh serve     # http://127.0.0.1:8052
```

To let a model help, set `LLM_GATEWAY_URL` to the base address of an OpenAI-style service that needs no key. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** pattern rules look in the payload text for some cloud access keys, private key headers, bearer tokens, dashed US social security numbers, email addresses and some card numbers. Matches are replaced before the first 160 characters are stored. The patterns are narrow: other spellings and other secrets pass through, and part of a long key or token can remain. The host, and a path that counted as evidence, are stored as sent.
- **Model input:** to judge traffic, the model gets host, path, title and request field names.
- **Shared state:** visitors share one in-memory store, and **Reset both tenants** clears it for everyone. Each tenant keeps its last 500 decisions.
- **Eval:** 14 labelled events and seven checks, including that the four sample sensitive strings are absent from stored decisions. It does not show coverage of real AI apps.
- **Not included:** the sensors. Each is represented by the event it would send.
