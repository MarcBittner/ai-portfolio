# Why did video playback get worse, and for whom

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When video starts slowly or stalls for some users, a support team has to find which
apps, servers or customers are hit and what changed. This app reads playback events, names
the bad group, shows the release that lines up, and drafts a note to the developer.

This project has no live demo at present. Run it on your own machine with the steps below.

All events, customers and releases are invented.

![Three incidents found in the sample stream](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/playback-incident-triage/docs/main.webp)

## Try it

1. Press **Send sample stream**. The counters show 6200 events received and 6000 stored.
2. Three incidents appear. Press the first row: a slow first frame on one SDK version, lined up with that version's release.
3. Press the third row: decoder errors for one customer, with a "focused" fix.
4. Press **Draft customer note**. With no model set up, the page says so. Open **Facts sent to the model** to see the evidence.
5. At the bottom, press **POST /api/events**. The event in the box reuses a stored id, so it is dropped as a duplicate.

## What it does

| Part of the page | What it does |
|---|---|
| Event pipeline | Takes events in and counts duplicates, late and rejected ones |
| Incidents found | The bad groups, the problem in each and the kind of fix |
| Evidence | The group against the rest, customers hit, matching release, and error codes when errors are the main problem |
| Customer note | A model's short draft, with the facts it was given |
| Send your own events | Posts events you type |

A session is bad when it has an error, a first frame over 2500 ms, or rebuffering over
1000 ms.

## How the AI is kept honest

- **Code finds the cause.** The group, the release and the fix kind are computed before a model is asked. The limit: a match is not proof of cause, and a release dated just after the problem began can still be shown.
- **The model gets the incident's summary line.** Raw events are not sent. The limit: the line can name a customer.
- **A note that ignores the evidence is hidden.** It needs at least three words of four or more characters that also appear in the facts. The limit: a wrong note that reuses those words is shown.
- **A retried event counts once.** The event id is the key. The limit: a different event reusing an id is dropped too.

![The evidence for one incident and its note panel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/playback-incident-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Player events] --> I[Ingest and dedupe by id]
  I --> S[Group search]
  S --> E[Evidence on the page]
  D[Release log in code] --> S
  E -->|Draft customer note| M[Chat completions endpoint]
  M --> C[Word overlap check] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. Events are kept in memory |
| AI | Optional. A chat completions endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
playback-triage
uvicorn playback_triage.api:app --port 8080
```

The third command prints the incidents in the sample. Then open port 8080 on your machine.

## Technical details

- **Search:** groups combine up to three of platform, SDK version, edge, rendition, codec and customer. A group needs 25 events and a 40% bad rate. The search takes the group that explains the most remaining bad sessions, weighted by its bad rate, then repeats. It stops when few bad sessions are left or no group qualifies.
- **Fix kind:** "durable" when bad sessions in the group come from two or more customers, "focused" when from one.
- **Ingest:** a batch holds up to 500 events. An event lacking an id, a time, a timing or a grouping field is rejected. The error field is not checked.
- **Privacy:** there is no sign-in. Visitors to one server share the events. The note request carries a visitor address.
- **Limits:** a restart clears the events. Some broken model replies end in a server error.
- **Tests:** they run on the planted faults and on stubbed model replies, not on real traffic.
