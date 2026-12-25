# Street condition map

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://street-condition-map.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

City staff who survey streets end up with thousands of sightings of dumped trash, potholes,
graffiti and empty buildings. This map answers a plain English question about them and shows
the result as hexagons that open into single sightings as you zoom in.

**Live demo: [street-condition-map.demo.tanglement.ai](https://street-condition-map.demo.tanglement.ai)**

The city, Brightwater, and its 930 sightings are invented.

![The map zoomed to a school, with the answer and the query that ran](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/street-condition-map/docs/main.webp)

## Try it

1. Open the page. The first question has already run, and the map is zoomed to the school.
2. Press a hexagon. At the deepest zoom the hexagons become single sightings. Press one to see its severity, confidence and the survey passes it was seen in.
3. Under **Ask the map**, choose the third suggested question, about potholes fixed in Old Mill.
4. Tick **Let the model read the question** and choose the second suggested question. Badges say who wrote the query, and name the model when a backup one answered.
5. Choose the fourth suggestion, a request to email owners. It is refused. Then press **Show the eval**.

## What it does

| Part | What it does |
|---|---|
| Ask the map | Four suggested questions and a box for your own |
| Answer | A short answer, the query that ran, the matching PostGIS statement and counts |
| Map | Hexagon bins at three zoom steps and single sightings at the fourth |
| Eval | 18 labelled questions, correct counts for each field and two known gaps |

## How the AI is kept honest

- **The model proposes a query, and code checks it.** The reply is read as a query with a fixed set of fields. An unknown field name, an unknown word or a number out of range is rejected, and the keyword parser reads the question instead. An empty name or list counts as no filter, and a wrongly shaped value can cause a server error. The limit: a valid query can still misread the question.
- **The query model sees the question, not the sightings.** It does not write SQL. The call that words the answer gets the question and some of the counts.
- **Numbers in the wording are checked.** Each run of digits in the model's text must be a number the query computed, or 1, 2 or 3, or the wording is rejected. Numbers spelled as words are not checked, and a real count used for the wrong thing passes.
- **Some requests are refused before any model call.** Code looks for words such as email, delete or dispatch. It can refuse an innocent question that uses one of them, and a request worded another way gets through, though the service has no way to change the data.

![The answer panel after a question read by the model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/street-condition-map/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser with SVG map] --> A[FastAPI]
  A --> G{Refused words}
  G --> P[Keyword parser]
  G --> M[Model gateway]
  M --> V[Query validation]
  V -->|rejected| P
  P --> Q[Query over memory]
  V --> Q
  Q --> W[Answer wording and number check]
  B -->|tiles| A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Screen | One static HTML page with an SVG map and no build step |
| Data | Made-up sightings from a fixed seed, held in memory |
| Model | An optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and a parser eval run as a module |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python -m street_condition_map.evalrun
.venv/bin/uvicorn street_condition_map.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Without a model:** with `LLM_GATEWAY_URL` unset, the tick box still works but says the model is unavailable and uses the keyword parser.
- **Eval:** the parser was written against the 18 questions, so its score guards against regressions and says nothing about new questions.
- **Data:** three survey passes over six districts. "New" means first seen in the last pass. "Resolved" means not seen in the last pass.
- **Map:** the hexagons measure 320, 160 and 80 metres from centre to corner. The hexagon grid is written here and is not the H3 library. There is no outside map provider.
- **PostGIS:** the statement on screen is shown, not run. The demo filters its data in Python.
- **Privacy:** there is no sign-in. The page is read only.
