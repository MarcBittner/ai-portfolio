# Site alarm ticket triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-alarm-ticket-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When one power unit fails in a data center, many alarms arrive at once and the on-call engineer
has to find the cause among them. This app reads the alarm queue, groups alarms by root cause
and opens one ticket per cause with a response deadline.

**Live demo: [site-alarm-ticket-triage.demo.tanglement.ai](https://site-alarm-ticket-triage.demo.tanglement.ai)**

All sites, equipment and alarms are invented.

![Tickets from an alarm storm with one opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-alarm-ticket-triage/docs/main.webp)

## Try it

1. Press **1. Replay the storm**. The queue line shows duplicate deliveries dropped and two bad messages set aside, and 48 alarms become 9 tickets.
2. Press **2. Open the Ashburn power ticket**. One battery fault explains four other alarms, and a rack heating up raises the ticket to P1.
3. Press **3. Draft its text with AI**. The ticket text appears, with a line saying whether a model or the rules wrote it.
4. Press **4. Planned test at Dallas**. Three alarms from a planned battery test open no ticket. A door forced open during the same window still does.
5. Press **5. Let 30 minutes pass**. Four tickets that nobody acknowledged page their on-call lead.

**6. Show the eval** scores generated storms and reports how many it got wrong.

## What it does

- **Alarm queue.** One alarm per line, which you can edit and send again with **Replay this feed**.
- **Tickets.** Priority, site and root, queue, state and time left.
- **Ticket detail.** The root alarm, what followed from it, the runbook and the drafted text.
- **Audit log.** The latest entries of a chained log of ticket events.
- **Eval.** Results on 8 generated storms with known causes.

## How the AI is kept honest

The rules decide the cause and the priority. A model may add a short sentence to the ticket text.

- **The cause comes from the site's equipment tree.** Within one replay, an alarm can join one higher up the tree that fired up to 10 minutes before it. Some chains of three alarms spread over more than 10 minutes cause a server error.
- **Code writes the facts and the routing.** The model is given the facts line and its sentence is placed between the two.
- **The sentence is screened.** It is dropped if it is longer than 300 characters or has a run of digits whose value is not in the ticket's facts. Numbers in words pass, and nothing tests whether it is true.
- **A forced door gets past planned work.** Other alarm types that start inside a maintenance window, on the equipment it covers, open no ticket.

![A planned battery test suppressed beside a forced door ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-alarm-ticket-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Queue messages] --> I[Check and de-duplicate]
  I --> C[Correlate by equipment tree]
  C --> T[Ticket store and deadlines]
  T --> L[Hash-chained log]
  T --> D[Draft text]
  D -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory, per page load |
| AI | Optional model behind a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8031. Set `LLM_GATEWAY_URL` to use a model; without it the ticket text is the facts and routing lines.

## Technical details

- **Queue rules:** repeated deliveries are dropped by alarm id. Repeats from the same equipment within 120 seconds become one event. A message with a missing field, or an unknown site, equipment or type, is listed with its reason. Up to 500 lines are accepted per replay.
- **Priority:** set by alarm type, with some tickets raised above that.
- **Deadlines:** 15, 60, 240 or 1440 minutes from P1 to P4. A ticket is paged once.
- **Repeat storms:** sending the same storm again in one session opens no new ticket.
- **Evaluation:** 4 seeds in 2 variants. In the variant with a late alarm, that alarm opens its own ticket in all four runs, and the page lists this as a miss.
- **Privacy:** no sign-in and no database. Tickets are lost on restart or page reload. If a gateway is set, the app sends it the facts line and a visitor address.
- **Tests:** they cover ingestion, correlation, suppression, deadlines, the draft screen and the API.
