# Crew note map pin

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://crew-note-map-pin-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Leaflet](https://img.shields.io/badge/Leaflet-199900?logo=leaflet&logoColor=white)](https://leafletjs.com/)

After a storm, road crews send voice notes: "culvert washed out, left bank, 300 yards below the
bridge". Someone has to turn each one into a pin on the map, and a pin on the wrong culvert sends
the repair crew to the wrong side of the river. This app sets a pin when the words and the phone's
position agree on one asset. Otherwise it writes the question that settles it.

**Live demo: [crew-note-map-pin-demo.tanglement.dev](https://crew-note-map-pin-demo.tanglement.dev)**

The valley, the notes, the assets and the picture from the air are invented.

![A crew note whose words and phone position point to different sides of a river](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crew-note-map-pin/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The first note is open. Its words fit C-13, but the phone was on the other bank, 7 m from C-23. No pin is set.
2. Press **Crew was not next to it**: pin C-13. The pin moves to the bank the crew described. Press **Add to test notes**.
3. Press **Next open note**. Two culverts on one road are close together. Press **C-16**, the one to the east.
4. Press **Release check**. Five versions of the note reader run on the test notes, yours included. "Let the words overrule the phone" saves 8 questions and is held for 2 wrong pins.
5. Press **Show wrong pins**, then **Open note** 37 on the map. Here the crew said left and meant right.

## Screens

| Screen | What it does |
|---|---|
| Crew notes | The notes, the map with the area each fact allows, the question for the crew, the pins and a shift report |
| Release check | Runs proposed changes on notes with a known right asset and says which may go out |
| Write your own note | Your own words, a phone position you press on the map, and your own GeoJSON map |

## How the AI is kept honest

- **The model reads, code decides.** The model lists the facts a note states. Fixed geometry picks the asset. The limit: a fact that both readers miss is not used, which can lead to one more question.
- **A fact needs the crew's own words.** The model quotes the note. Code looks for the quote, then for the number, unit, direction or name inside it, and drops the fact if one is missing. The limit: this checks words, not meaning, so a quote taken out of its context can pass.
- **Two readers are compared.** Fixed rules read the note too. Where they differ, the fact is left out. The limit: the rules know a set of common phrases, not free speech.
- **A close second stops the pin.** If another asset misses by less than 40 m, the crew is asked. The limit: a guess that is far enough off still lands on a neighbour.
- **It works without a model.** With no gateway, or one that fails, the fixed rules read alone and the panel says so.

![The release check, with one change held for two wrong pins](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crew-note-map-pin/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page with Leaflet] --> A[FastAPI]
  A --> R[reader.py: fixed rules]
  A --> M[model.py: ask and check quotes]
  M -. optional .-> G[Model gateway]
  R --> S[solver.py: slack in metres per asset]
  M --> S
  S --> B
  T[trial.py: test notes] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite, Leaflet |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Geometry | NumPy, with the projection, line and cone rules in `geo.py` |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/crew-note-map-pin
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn notepin.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Slack:** each fact gives each asset a number of metres inside or outside it. The shaded areas come from the same functions, run over a grid.
- **Phone:** its reported accuracy is widened to hold 95% of errors, plus 75 m of standing distance. After one minute it grows by 8 m a second, and past 1,500 m it is not used.
- **Release rule:** one wrong pin holds a change. With no wrong pin, 59 clean pins are needed to say that under 5% are wrong, with 95% confidence. The sample has fewer, so its best advice at 5% is a person checking each pin.
- **Data:** 40 assets and 40 invented test notes. Four of them were written to break changes that look good, so the counts say nothing about real crews.
- **Privacy:** notes and answers stay in the browser. The server keeps recent readings and maps in memory, not on disk. A connected gateway receives the note's words and the map's names, not the phone's position.
- **Own map:** up to 40 km across. Files in metres or with latitude first are refused with the reason. It is not used in Release check.
- **Not included:** speech to text, sign-in, sending the question to the crew, PostGIS, map tiles, and detecting damage in imagery.
