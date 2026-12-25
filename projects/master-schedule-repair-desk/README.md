# School timetable repair desk

[![Live demo: switched off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/master-schedule-repair-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A school timetable breaks when a lab closes or a teacher goes on leave. Someone has to move classes
without leaving students without a seat. This desk shows what broke, lists ways to repair
it one class at a time, and drafts the note to teachers.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/master-schedule-repair-desk)**

Run it on your machine. The school, staff and students are
invented.

![The timetable with a closed lab and the ranked repairs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/master-schedule-repair-desk/docs/main.webp)

## Try it

1. Start the app (see Run it) and open **Schedule and repair**. Tick **Lab 2 is closed for a ventilation repair**. Three problems open and 534 of 576 course requests are seated.
2. Press **Suggest a repair**. You see candidate moves with the requests left unmet. Press **Apply** on row A. Suggest and apply twice more, until there are no conflicts and 568 are seated.
3. Open **Notice to teachers** and press **Draft notice**. You see the facts of the repair, and a draft if a configured model answers.
4. Back on the first tab, untick the lab and tick **Ms Green is on leave for the term**. Press **Suggest a repair**. No legal move exists and a person has to decide.
5. Open **Check the checks** for the rule tests, the repair comparison and the answer guards.

## Screens

| Screen | What it does |
|---|---|
| Schedule and repair | The room by period grid, the open problems and the suggested moves |
| Notice to teachers | Drafts a short note about the applied repairs |
| Check the checks | Rule tests, six disruptions repaired two ways, and the answer checks |

## How the AI is kept honest

- **The model picks among moves that code produced.** Its answer counts only if it gives a listed letter, as "pick=B" or alone on a line. The limit: a listed letter that is a poor choice is still accepted.
- **A draft notice is compared with the repair facts.** Code matches some shapes, such as S07, R104, "Ms Green" or a plain number, and rejects a draft with a match the facts lack, or with a listed promise word. The limit: much passes, such as "9th", "Mr. Smith", "the gym" or a wrong pairing.
- **The server replays each repair.** A move that is not one of the code's legal moves at that point is refused, though legal moves not shown on screen are accepted. The checker looks for certification, availability, leave, room type, closed rooms, double booking and teacher load. A listed move can still open a new double booking, which the grid then marks.
- **Stopping is a result.** When the first broken section has no legal move, the desk offers none, even if a later section could be fixed. It moves one section at a time, so it does not search swaps of two sections.

![The check tab with the repair comparison and the answer guards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/master-schedule-repair-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: ticks and applied moves] --> A[FastAPI]
  A --> R[Replay and rule checker]
  R --> P[Student placement]
  R --> O[Candidate moves, ranked]
  O -.->|optional| M[Chat completions endpoint]
  A -.->|notice| M
  M --> C{Code check}
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Rules and search | Plain Python |
| Page | One HTML file with its own script |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run from the project folder.

```bash
pip install -e '.[dev]'
pytest -q
# export LLM_GATEWAY_URL=...   # optional, a /v1/chat/completions server that needs no model name or key
uvicorn msr.api:app --app-dir src      # http://localhost:8000
```

Without a model the page keeps the code's ranking and says the model was not used.

## Technical details

- **The school:** 28 course sections in 7 rooms and 7 periods, 96 students asking for 576 seats and 8 teachers.
- **Seats:** students are placed first come first served, each getting distinct periods, within room sizes.
- **Ranking:** moves for the first broken section are sorted by unmet requests. The best six are then re-ranked by where a greedy repair ends, and up to five are shown.
- **Comparison:** taking the first choice each time leaves fewer requests unmet than taking the listed move that comes first by period and room, in four of the six disruptions, and the same in two.
- **Privacy:** with a model configured, the problem text, options or repair facts are sent to it, with your network address as a header. A caller can forge that address.
- **Limits:** no database and no sign-in. Ticked disruptions and applied moves are kept in the browser page and lost on reload.
