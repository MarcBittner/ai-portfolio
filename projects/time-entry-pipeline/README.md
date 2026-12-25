# A day of work turned into time entries

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://time-entry-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Lawyers bill their time in small steps, and much of it is lost in document edits, emails and
calls that nobody writes down. This app takes one day of that raw activity and drafts time
entries that a person can check.

**Live demo: [time-entry-pipeline-demo.tanglement.dev](https://time-entry-pipeline-demo.tanglement.dev)**

All matters, people and activity are invented.

![A day of activity beside the proposed time entries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/time-entry-pipeline/docs/main.webp)

## Try it

1. The page opens with a sample day. Press **Run pipeline**. Billable hours and entries appear, then the text of each entry fills in.
2. Under each entry's text, see whether a model wrote it or a rule did, and why a model line was rejected.
3. Under **Needs review**, press **Ask model** on a row. A usable suggestion is picked in the list. Press **Accept** and the hours are worked out again.
4. Scroll to **Eval on 60 labelled days** and read the table under "Where it goes wrong".

## What it does

| Part | What it does |
|---|---|
| Activity stream | The day's events with time, length, source and the matter given to it, or a review or non-billable mark |
| Proposed time entries | Billable hours, then one entry per stretch of work on a matter |
| Needs review | Events the rules could not place, for a person to decide |
| Eval | Scores the rules on generated days and lists the events given the wrong matter |

A drop-down also loads two other sample days.

## How the AI is kept honest

- **Code works out the time.** A stretch ends when the matter changes, at a non-billable or unplaced event, or after a gap over 15 minutes. Its active minutes are rounded up to six-minute steps. The model does not set minutes.
- **Unclear events are left for a person.** A matter needs a keyword score of 3 or more, 2 ahead of the next. A close neighbouring event can settle it too. A confident score can still be wrong.
- **The model's line is checked.** A rule-built line replaces it when a simple check finds it over 30 words, sees a second sentence, or cannot find a capitalised word or a number in the activity or matter name. The check misses some cases, and invented facts in ordinary words pass.
- **A suggestion must name a listed matter.** A reply is used when it contains exactly one of the offered matter ids. A suggestion changes the hours only after you press **Accept**.

![A rejected model line and the rule-built line shown instead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/time-entry-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded sample day] --> A[Match events to matters]
  A --> S[Group and round]
  S --> P[Browser page]
  P -->|one call per entry| V[Line checker]
  V -.-> M[Model gateway, optional]
  A -.->|Ask model| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | A chat-completions gateway |
| Tests | pytest and a scored eval |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
python -m timeentry.evaluate --gate
uvicorn timeentry.api:app --port 8080
```

## Technical details

- **Matching:** a strong keyword scores 3, a weak one 1. A matter number counts twice, so it scores 6. An event with no score and a non-billable keyword is marked non-billable.
- **Data:** each day is generated from a seed. No database is used, and the page sends the seed and your choices with each run.
- **Model:** `LLM_GATEWAY_URL` points at the gateway. Without it the entry text is built by rules, and the page says so.
- **Eval:** 60 seeded days, 1,368 events. It gives the wrong matter to 3.7% of the events it assigns, assigns 97.6% without review and recovers 94.7% of the billable hours in the answer key.
- **Gate:** `--gate` fails the run if wrong assignments pass 4%, coverage or recovered hours fall under 90%, an exactly matched entry is off by more than 6 minutes, or it runs under 20,000 events a second.
- **Limits:** the numbers describe generated data, not real work. One kind of memo names two matters and causes most of the wrong assignments.
