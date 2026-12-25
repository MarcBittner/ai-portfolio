# Team coding agent review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-agent-leverage-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A manager whose team writes code with AI agents wants to know whether the agents really save
time. Where an engineer has enough of both, this app compares assisted and unassisted
pull requests, counts the follow-up fixes, and drafts notes for the next one-to-one meeting.

**Live demo: [open the team review](https://team-agent-leverage-review.demo.tanglement.ai)**

The team of seven, up to 12 weeks of their work and all figures are invented.

![The team table with each engineer's estimate and measured saving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-agent-leverage-review/docs/main.webp)

## Try it

1. Read the table under **1. Team**. Dana K. says 40% and measures 0%, marked "claim not supported". Theo R. and Sam O. get no verdict.
2. Click the Dana K. row. A dot plot shows the pull requests by week, and a brief written by code cites some of them.
3. Press **Try to break the checks**. Five sample replies go through the same checks as a model's reply. For Dana K., one is accepted and four are rejected, each with the reason.
4. Press **Write with the model**. A reply that passes the checks is shown as the model's wording.
5. In the **Engineer** list pick Marcus T.: merges are 39% faster, but 48% need a follow-up fix against 20%. Then open **3. Eval** to see how often the measurement finds the planted effect.

## Screens

| Screen | What it does |
|---|---|
| Team | Each engineer's own estimate and verdict, with the measured saving and range where there is enough data |
| One engineer | The dot plot, the brief and two buttons, plus medians, fix and test rates where there is enough data |
| Eval | Runs the measurement over 10 random teams and counts correct verdicts by class |

## How the AI is kept honest

- **Code computes the verdicts and numbers, and the model is only asked to reword the brief.** The limit: the wording can still be poor or misleading in ways the checks do not read.
- **A brief that cites another engineer's pull request is rejected.** The id must be one of a few examples code picked from that engineer's work. The limit: only ids written in that form are read as ids.
- **Numbers in a reply are checked against a list built from that engineer's figures.** The limit: it does not check where a number is used, and number words are not read.
- **On a no-change verdict, the reply is searched for words such as "saves" and "faster".** The limit: other wordings such as "quicker" or "savings" pass, and this check is off when fixes cancel a saving.

![One engineer's measurement, brief and rejected sample replies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-agent-leverage-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[FastAPI]
  D[Seeded team data] --> M[Measurement]
  M --> A
  A --> R[Brief written by code]
  A -->|on request| G[Model gateway]
  G --> V[Reply checks]
  V --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | A model behind a gateway, called only on request |
| Data | Invented pull requests from a fixed seed, held in memory |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
uvicorn leverage_review.api:app --port 8080
```

Then open port 8080 on your own machine. Set `LLM_GATEWAY_URL` to use a model. Without it the brief stays code-written.

## Technical details

- **Measure:** hours to merge plus follow-up fix time, compared as medians with a 95% interval from 600 resamples. Fewer than six assisted or six unassisted pull requests means no verdict.
- **Verdicts:** a saving counts when the whole interval, fixes included, shows less time. If only merge time does, the fixes are said to cancel the saving.
- **Privacy:** there is no sign-in. A model request includes the engineer's name, the brief and the titles of the cited pull requests.
- **Untrusted text:** pull request titles are labelled as untrusted in the request. One invented title holds a planted instruction. The labelling is a request to the model, not a guard.
- **Tests and eval:** for engineers with about 60 pull requests the eval finds most planted effects, not all of them.
- **Not included:** connections to real code hosts, accounts and stored history.
